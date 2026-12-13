import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

import e2_artifacts
from e2_artifacts import published_files, verify_e2_split, verify_second
from e2_budget_matrix import ARTIFACTS, bound_inputs
from e3_matched_fpr import load_second
from experiment_identity import DATASETS
from nsl_core import bundle_files, paths, RECIPE
from threshold_audit import file_sha256


DATASET = "nsl-kdd"
DISPLAY, CLASSES = DATASETS[DATASET]
NAMES = list(CLASSES)
ATTACK_IDS = list(range(1, len(NAMES)))
SEED = 42
FILES = ("model.joblib", "label_map.json", "test_proba.npy")


def write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


@pytest.fixture
def archive(tmp_path):
    prepared = tmp_path / "prepared"
    prepared.mkdir()
    for name in ARTIFACTS:
        (prepared / name).write_text(name, encoding="utf-8")
    write_json(prepared / "meta.json", {
        "dataset": DISPLAY, "class_names": NAMES, "normal_class": NAMES[0], "oversample": "none",
    })
    root = tmp_path / "experiment"
    run = root / DATASET / "lgbm_none" / "seed42" / "runs" / "lgbm_none" / "seed42"
    run.mkdir(parents=True)
    for name in FILES:
        (run / name).write_text(name, encoding="utf-8")
    write_json(run / "label_map.json", {
        "names": NAMES[1:], "original_ids": ATTACK_IDS, "normal_class": NAMES[0], "all_classes": False,
    })
    manifest = root / "manifest.json"
    plan = {"none": {"epochs": 1}, "balanced": {"epochs": 1}}
    write_json(manifest, {"datasets": {DATASET: {
        "seeds": [SEED], "attack_rows": 4, "balanced_rows": 4, "tabnet_budget": plan,
        "data_sha256": {name: file_sha256(prepared / name) for name in ARTIFACTS},
    }}})
    code = Path(e2_artifacts.__file__).parent
    binding = bound_inputs(code, root, DATASET, prepared, "lgbm", "none", SEED, plan, 4, 1)
    marker = run.parents[2] / "complete.json"
    receipt = {
        "dataset": DATASET, "model": "lgbm", "resampling_method": "none", "seed": SEED, "budget": None,
        "marker_version": 2, "binding": binding, "files_sha256": {name: file_sha256(run / name) for name in FILES},
    }
    write_json(marker, receipt)
    return prepared, root / DATASET, run, marker, receipt


def test_reads_exact_v2_artifacts_before_model_loader(archive, monkeypatch):
    import joblib

    prepared, root, run, _, receipt = archive
    assert verify_e2_split(root.parent, DATASET, prepared) == receipt["binding"]["data_sha256"]
    class_model = type("Model", (), {"classes_": list(range(len(ATTACK_IDS)))})()
    loaded = []
    def loader(path):
        loaded.append(path)
        return class_model
    monkeypatch.setattr(joblib, "load", loader)
    model, hashes = load_second(root, SEED, "lgbm", "none", NAMES, ATTACK_IDS,
                                extra_files=("test_proba.npy",))
    assert model is class_model
    assert hashes == receipt["files_sha256"]
    assert loaded == [run / "model.joblib"]
    (run / "test_proba.npy").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint mismatch: test_proba.npy"):
        load_second(root, SEED, "lgbm", "none", NAMES, ATTACK_IDS, extra_files=("test_proba.npy",))
    (run / "model.joblib").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint mismatch: model.joblib"):
        load_second(root, SEED, "lgbm", "none", NAMES, ATTACK_IDS)
    assert loaded == [run / "model.joblib"]


def test_refuses_reused_manifest_or_receipt_for_another_split(archive):
    prepared, root, _, marker, receipt = archive
    write_json(marker, {**receipt, "binding": {**receipt["binding"], "seed": 43}})
    with pytest.raises(ValueError, match="binding differs"):
        verify_second(root, SEED, "lgbm", "none", NAMES)
    write_json(marker, receipt)
    manifest = root.parent / "manifest.json"
    with manifest.open("a", encoding="utf-8") as fp:
        fp.write("\n")
    with pytest.raises(ValueError, match="binding differs"):
        verify_second(root, SEED, "lgbm", "none", NAMES)
    (prepared / "X_test.pkl").write_text("unbound test rows", encoding="utf-8")
    with pytest.raises(ValueError, match="Prepared split differs"):
        verify_e2_split(root.parent, DATASET, prepared)


def test_legacy_requires_published_split_and_checkpoint(archive, tmp_path, monkeypatch):
    _, root, run, marker, receipt = archive
    old = {key: receipt[key] for key in ("dataset", "model", "resampling_method", "seed")}
    write_json(marker, old)
    with pytest.raises(ValueError, match="differs from the published E3"):
        verify_second(root, SEED, "lgbm", "none", NAMES)
    monkeypatch.setattr(e2_artifacts, "PUBLISHED", tmp_path)
    reference = tmp_path / "e3-matched"
    reference.mkdir()
    hashes = {name: receipt["files_sha256"][name] for name in FILES[:2]}
    write_json(reference / "audit.json", {
        "manifest": {"datasets": {DATASET: {"data_sha256": receipt["binding"]["data_sha256"]}}},
        "runs": [{"dataset": DATASET, "seed": SEED, "system": "two_lgbm", "stage2": hashes}],
    })
    assert verify_second(root, SEED, "lgbm", "none", NAMES) == (run, hashes)
    (run / "label_map.json").write_text("unbound labels", encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint mismatch: label_map.json"):
        verify_second(root, SEED, "lgbm", "none", NAMES)
    write_json(marker, {**old, "marker_version": 1})
    with pytest.raises(ValueError, match="Unsupported E2 receipt version"):
        verify_second(root, SEED, "lgbm", "none", NAMES)


def test_legacy_portable_bundle_uses_inventory_after_move(tmp_path):
    bundle = tmp_path / "bundle"
    package = paths(bundle, SEED)
    files = bundle_files(bundle, SEED)
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(path.name, encoding="utf-8")
    write_json(package["experiment"] / "manifest.json", {
        "datasets": {DATASET: {"data_sha256": {
            name: file_sha256(package["prepared"] / name) for name in ARTIFACTS}}},
    })
    def make_receipt(version=None):
        old = {"dataset": DATASET, "model": "tabnet", "resampling_method": "kmeans_smote", "seed": SEED}
        if version is not None:
            old["marker_version"] = version
        write_json(package["stage2_job"] / "complete.json", old)
        write_json(bundle / "bundle.json", {"schema_version": 1, "recipe": RECIPE, "seed": SEED, "files": {
            path.relative_to(bundle).as_posix(): file_sha256(path) for path in files}})
    make_receipt(2)
    with pytest.raises(ValueError, match="Incomplete E2 receipt"):
        verify_second(package["experiment"] / DATASET, SEED, "tabnet", "kmeans_smote", NAMES, legacy_bundle=bundle)
    make_receipt()
    moved = bundle.rename(tmp_path / "moved")
    run, hashes = verify_second(moved / "experiment" / DATASET, SEED, "tabnet", "kmeans_smote", NAMES,
                                legacy_bundle=moved)
    assert run == paths(moved, SEED)["stage2"]
    assert set(hashes) == {"model.zip", "model.json", "label_map.json"}
    (run / "model.zip").write_text("damaged package", encoding="utf-8")
    with pytest.raises(ValueError, match="bundle hash mismatch"):
        verify_second(moved / "experiment" / DATASET, SEED, "tabnet", "kmeans_smote", NAMES, legacy_bundle=moved)


@pytest.mark.parametrize("dataset", ["nsl-kdd", "cicids-2017"])
def test_published_e6_probability_hashes_agree_with_e3_checkpoint(dataset):
    historic = e2_artifacts.read_json(e2_artifacts.PUBLISHED / "e3-matched" / "audit.json")
    data = historic["manifest"]["datasets"][dataset]["data_sha256"]
    for seed in range(42, 47):
        hashes = published_files(dataset, seed, "tabnet", "kmeans_smote", data, ("test_proba.npy",))
        assert len(hashes["test_proba.npy"]) == 64
