"""Re-run the handed-off seven-model single-stage multiclass baseline with receipts.

This is a new, explicitly versioned protocol. It uses the current leak-free
prepared train/validation/test artifacts and never tunes on test data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

from All_models import PAPER_MODELS  # noqa: E402
from experiment_identity import DATASETS, check_dataset  # noqa: E402

DATA_ARGS = ("nsl-kdd", "cicids-2017", "simargl2021")
PARTS = ("X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl", "meta.json")
SEEDS = (42, 43, 44, 45, 46)
PROTOCOL = "p0-multiclass-current-prepared-v2"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def atomic_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def file_identity(directory: Path):
    missing = [name for name in PARTS if not (directory / name).is_file()]
    if missing:
        raise FileNotFoundError(f"{directory}: missing prepared inputs {missing}")
    return {name: sha256(directory / name) for name in PARTS}


def package_versions():
    import numpy
    import pandas
    import sklearn
    try:
        import lightgbm
        lgbm = lightgbm.__version__
    except Exception:
        lgbm = None
    try:
        import tensorflow as tf
        tensorflow = tf.__version__
        gpus = [d.name for d in tf.config.list_physical_devices("GPU")]
    except Exception:
        tensorflow, gpus = None, []
    return {"python": platform.python_version(), "platform": platform.platform(), "numpy": numpy.__version__,
            "pandas": pandas.__version__, "scikit_learn": sklearn.__version__, "lightgbm": lgbm,
            "tensorflow": tensorflow, "tensorflow_visible_gpus": gpus}


def current_code_hashes():
    return {name: sha256(FRAMEWORK / name) for name in
            ("p0_multiclass_matrix.py", "All_models.py", "experiment_identity.py")}


def split_support(y, names):
    import numpy as np
    values, counts = np.unique(np.asarray(y, dtype=int), return_counts=True)
    support = {name: 0 for name in names}
    for value, count in zip(values.tolist(), counts.tolist()):
        if not 0 <= int(value) < len(names):
            raise ValueError(f"Label id {value} is outside class map")
        support[names[int(value)]] = int(count)
    if any(v == 0 for v in support.values()):
        raise ValueError(f"A split is missing at least one class: {support}")
    return support


def infer_probabilities(model, model_name, X, n_classes, batch_size=8192):
    import numpy as np
    parts = []
    for start in range(0, len(X), batch_size):
        block = X.iloc[start:start + batch_size]
        if model_name == "dnn":
            output = model(block.to_numpy(dtype=np.float32), training=False)
            parts.append(np.asarray(output, dtype=np.float64))
        else:
            parts.append(np.asarray(model.predict_proba(block), dtype=np.float64))
    result = np.concatenate(parts, axis=0)
    if result.shape != (len(X), n_classes):
        raise ValueError(f"Unexpected probability shape {result.shape}")
    if hasattr(model, "classes_") and list(model.classes_) != list(range(n_classes)):
        raise ValueError(f"Classifier class order differs from metadata: {model.classes_}")
    if not np.isfinite(result).all() or not (result >= -1e-8).all():
        raise ValueError("Predicted probabilities are non-finite or negative")
    if not (abs(result.sum(axis=1) - 1) <= 1e-5).all():
        raise ValueError("Predicted probability rows do not sum to one")
    return result


def train_p0_model(model_key, X_train, y_train, X_val, y_val, n_classes, seed, max_epochs, patience):
    """Use a consistent, standard AdaBoost recipe; delegate other model recipes to the shared runner."""
    import time
    if model_key == "ada":
        from sklearn.ensemble import AdaBoostClassifier

        start = time.perf_counter()
        model = AdaBoostClassifier(n_estimators=100, learning_rate=0.5, algorithm="SAMME", random_state=seed)
        model.fit(X_train, y_train)
        elapsed = time.perf_counter() - start
        return model, "ada", {"recipe": "default decision stump; algorithm=SAMME; n_estimators=100; learning_rate=0.5; no class weights"}, elapsed
    from All_models import build_and_train_model
    return build_and_train_model(model_key, X_train, y_train, X_val, y_val, n_classes=n_classes,
                                 seed=seed, max_epochs=max_epochs, patience=patience)


def worker(args):
    import numpy as np
    from All_models import build_and_train_model, evaluate_predictions, load_artifacts, load_dataset_meta, set_seed

    data_dir, pending = Path(args.data_dir), Path(args.pending)
    names, normal = load_dataset_meta(str(data_dir))
    if normal != names.index(names[0]):
        raise ValueError("Prepared data must preserve the declared normal-class order")
    X_train, X_val, X_test, y_train, y_val, y_test = load_artifacts(str(data_dir))
    y_train, y_val, y_test = (np.asarray(x, dtype=np.int64) for x in (y_train, y_val, y_test))
    supports = {"train": split_support(y_train, names), "validation": split_support(y_val, names),
                "test": split_support(y_test, names)}
    feature_names = X_train.columns.tolist()
    if (X_val.columns.tolist() != feature_names or X_test.columns.tolist() != feature_names
            or not np.isin(np.concatenate((y_train, y_val, y_test)), np.arange(len(names))).all()):
        raise ValueError("Split schema or label IDs do not match metadata")

    set_seed(args.seed)
    model, actual_name, train_info, train_s = train_p0_model(
        args.model, X_train, y_train, X_val, y_val, n_classes=len(names), seed=args.seed,
        max_epochs=args.max_epochs, patience=args.patience)
    if actual_name != args.model:
        raise ValueError(f"Model identity changed: requested {args.model}, got {actual_name}")
    p_val = infer_probabilities(model, actual_name, X_val, len(names))
    val = evaluate_predictions(y_val, np.argmax(p_val, axis=1), p_val, names, normal,
                              split="validation", verbose=False)
    start = time.perf_counter()
    p_test = infer_probabilities(model, actual_name, X_test, len(names))
    test_s = time.perf_counter() - start
    y_pred = np.argmax(p_test, axis=1)
    test = evaluate_predictions(y_test, y_pred, p_test, names, normal, split="test", verbose=False)

    import joblib
    if actual_name == "dnn":
        model_path = pending / "model.keras"
        model.save(model_path)
    else:
        model_path = pending / "model.joblib"
        joblib.dump(model, model_path)
    pred_path = pending / "test_pred.npy"
    np.save(pred_path, y_pred.astype(np.int16), allow_pickle=False)
    record = {
        "protocol": PROTOCOL, "dataset": args.dataset, "model": actual_name, "seed": args.seed,
        "selection_split": "validation", "feature_count": len(feature_names),
        "feature_names_sha256": canonical_hash(feature_names), "class_names": names,
        "normal_class": names[normal], "class_support": supports,
        "split_sizes": {"train": len(y_train), "validation": len(y_val), "test": len(y_test)},
        "max_epochs": args.max_epochs, "patience": args.patience, "training_info": train_info,
        "train_time_s": float(train_s), "test_inference_time_s": float(test_s),
        "validation": val, "test": test,
        "versions": package_versions(),
    }
    atomic_json(pending / "metrics.json", record)
    receipt = {"run_identity": args.run_identity, "input_sha256": json.loads(args.input_hashes),
               "code_sha256": json.loads(args.code_hashes), "metrics_sha256": sha256(pending / "metrics.json"),
               "model_file": model_path.name, "model_sha256": sha256(model_path),
               "test_pred_sha256": sha256(pred_path)}
    atomic_json(pending / "receipt.json", receipt)
    print(json.dumps({"dataset": args.dataset, "model": actual_name, "seed": args.seed,
                      "macro_f1_test": test["macro_f1"], "train_time_s": train_s,
                      "inference_time_s": test_s}, sort_keys=True), flush=True)


def valid_completed(run_dir: Path, run_identity: str):
    receipt_path, metrics_path = run_dir / "receipt.json", run_dir / "metrics.json"
    if not (receipt_path.is_file() and metrics_path.is_file()):
        return False
    receipt = json.loads(receipt_path.read_text())
    metrics = json.loads(metrics_path.read_text())
    model = run_dir / receipt.get("model_file", "")
    pred = run_dir / "test_pred.npy"
    return (receipt.get("run_identity") == run_identity and receipt.get("metrics_sha256") == sha256(metrics_path)
            and model.is_file() and receipt.get("model_sha256") == sha256(model)
            and pred.is_file() and receipt.get("test_pred_sha256") == sha256(pred)
            and metrics.get("protocol") == PROTOCOL)


def summarize(root: Path, datasets, models, seeds):
    import numpy as np
    metrics_rows, class_rows = [], []
    for dataset in datasets:
        for model in models:
            runs = []
            for seed in seeds:
                path = root / dataset / model / f"seed{seed}"
                if not valid_completed(path, json.loads((root / "manifest.json").read_text())[
                        "run_identities"][dataset][model][str(seed)]):
                    raise ValueError(f"Missing or invalid completed run: {path}")
                runs.append(json.loads((path / "metrics.json").read_text()))
            for split in ("validation", "test"):
                metrics = (r[split] for r in runs)
                metric_rows = list(metrics)
                keys = ("accuracy", "macro_f1", "weighted_f1", "mcc", "macro_auc", "bin_fpr", "bin_fnr")
                row = {"dataset": dataset, "model": model, "split": split, "seed_count": len(runs),
                       "seeds": " ".join(map(str, seeds))}
                for key in keys:
                    values = [float(m[key]) for m in metric_rows if key in m and math.isfinite(float(m[key]))]
                    if values:
                        row[f"{key}_mean"] = float(np.mean(values))
                        row[f"{key}_sd"] = float(np.std(values, ddof=1)) if len(values) > 1 else None
                for key in ("train_time_s", "test_inference_time_s"):
                    values = [float(r[key]) for r in runs]
                    row[f"{key}_mean"] = float(np.mean(values))
                    row[f"{key}_sd"] = float(np.std(values, ddof=1)) if len(values) > 1 else None
                metrics_rows.append(row)
                names = runs[0]["class_names"]
                for class_name in names:
                    entry = {"dataset": dataset, "model": model, "split": split,
                             "class_name": class_name, "support": runs[0]["class_support"][split][class_name],
                             "seed_count": len(runs)}
                    for metric in ("precision", "recall", "f1", "fnr"):
                        values = [float(r[split][f"{class_name}_{metric}"]) for r in runs]
                        entry[f"{metric}_mean"] = float(np.mean(values))
                        entry[f"{metric}_sd"] = float(np.std(values, ddof=1)) if len(values) > 1 else None
                    class_rows.append(entry)
    for name, rows in (("summary.csv", metrics_rows), ("classes.csv", class_rows)):
        path = root / name
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for dataset in DATA_ARGS:
        parser.add_argument(f"--{dataset}", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", choices=PAPER_MODELS, nargs="+", default=PAPER_MODELS)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    parser.add_argument("--max-epochs", type=int, default=30)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--dataset", choices=DATA_ARGS, help=argparse.SUPPRESS)
    parser.add_argument("--model", choices=PAPER_MODELS, help=argparse.SUPPRESS)
    parser.add_argument("--seed", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--pending", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--data-dir", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--run-identity", help=argparse.SUPPRESS)
    parser.add_argument("--input-hashes", help=argparse.SUPPRESS)
    parser.add_argument("--code-hashes", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    data_dirs = {name: getattr(args, name.replace("-", "_")) for name in DATA_ARGS}
    data_dirs = {k: v.resolve() for k, v in data_dirs.items() if v is not None}
    if not data_dirs or len(set(args.models)) != len(args.models) or len(set(args.seeds)) != len(args.seeds):
        parser.error("Provide at least one dataset and unique models/seeds")
    if args.max_epochs < 1 or args.patience < 1:
        parser.error("Epoch and patience values must be positive")
    identities = {name: check_dataset(name, path) for name, path in data_dirs.items()}
    inputs = {name: file_identity(path) for name, path in data_dirs.items()}
    code = current_code_hashes()
    run_ids = {}
    for dataset in data_dirs:
        run_ids[dataset] = {}
        for model in args.models:
            run_ids[dataset][model] = {}
            for seed in args.seeds:
                identity_payload = {"protocol": PROTOCOL, "dataset": dataset, "model": model, "seed": seed,
                                    "inputs": inputs[dataset], "code": code, "max_epochs": args.max_epochs,
                                    "patience": args.patience}
                run_ids[dataset][model][str(seed)] = canonical_hash(identity_payload)
    config = {"protocol": PROTOCOL, "datasets": list(data_dirs), "models": list(args.models), "seeds": args.seeds,
              "max_epochs": args.max_epochs, "patience": args.patience, "dataset_metadata": identities,
              "input_sha256": inputs, "code_sha256": code, "run_identities": run_ids}
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != config:
        parser.error("Resume refused: inputs, code or protocol differ. Choose a new --out.")
    if not manifest_path.exists():
        if any(root.iterdir()):
            parser.error("Refusing to adopt a nonempty output directory without a matching manifest.")
        atomic_json(manifest_path, config)
    for dataset, data_dir in data_dirs.items():
        for model in args.models:
            for seed in args.seeds:
                final = root / dataset / model / f"seed{seed}"
                run_id = run_ids[dataset][model][str(seed)]
                if valid_completed(final, run_id):
                    print(f"Retained verified {dataset}/{model}/seed{seed}", flush=True)
                    continue
                if final.exists():
                    raise ValueError(f"Existing run is incomplete or has invalid receipt; preserved at {final}")
                pending = final.with_name(f"seed{seed}.pending-{int(time.time())}-{os.getpid()}")
                pending.mkdir(parents=True)
                command = [sys.executable, str(Path(__file__).resolve()), "--worker", "--out", str(root),
                           "--dataset", dataset, "--data-dir", str(data_dir), "--model", model, "--seed", str(seed),
                           "--pending", str(pending), "--run-identity", run_id,
                           "--input-hashes", json.dumps(inputs[dataset]), "--code-hashes", json.dumps(code),
                           "--max-epochs", str(args.max_epochs), "--patience", str(args.patience)]
                log_path = pending / "run.log"
                env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", MKL_NUM_THREADS="2",
                           TF_NUM_INTEROP_THREADS="1", TF_NUM_INTRAOP_THREADS="2")
                with log_path.open("w", encoding="utf-8") as log:
                    status = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env).returncode
                if status != 0:
                    print(f"FAILED {dataset}/{model}/seed{seed}; diagnostics preserved at {pending}", flush=True)
                    raise SystemExit(status)
                # Do not include the run log in its receipt hash. Keep it as part of the preserved evidence.
                if not valid_completed(pending, run_id):
                    raise ValueError(f"Worker returned an invalid receipt: {pending}")
                final.parent.mkdir(parents=True, exist_ok=True)
                os.replace(pending, final)
                print(f"Completed {dataset}/{model}/seed{seed}", flush=True)
    summarize(root, list(data_dirs), args.models, args.seeds)
    print(f"P0 matrix complete: {root / 'summary.csv'}", flush=True)


if __name__ == "__main__":
    main()
