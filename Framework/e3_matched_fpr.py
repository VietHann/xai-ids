"""End-to-end E3 audit at a shared validation FPR budget (no test tuning)."""
import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, matthews_corrcoef, average_precision_score, roc_auc_score

from All_models import load_artifacts, load_dataset_meta
from threshold_audit import file_sha256, operating_point, select_threshold, verify_score_manifest


def validated_probs(p, rows, classes):
    p = np.asarray(p, dtype=np.float64)
    if p.shape != (rows, classes) or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Invalid shape or range for class scores")
    if not np.allclose(p.sum(axis=1), 1, atol=1e-5):
        raise ValueError("Class probability rows must sum to one")
    return p


def decisions(p_attack, cutoff, attack_probs, class_ids, normal):
    p = np.asarray(p_attack, dtype=np.float64)
    if p.ndim != 1 or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Invalid binary scores")
    mask = p >= cutoff
    ids = np.asarray(class_ids, dtype=np.int64)
    q = validated_probs(attack_probs, int(mask.sum()), len(ids))
    result = np.full(len(p), normal, dtype=np.int64)
    if mask.any():
        result[mask] = ids[np.argmax(q, axis=1)]
    return result


def conditional_attack_scores(full, mask, ids):
    q = full[mask][:, ids]
    total = q.sum(axis=1, keepdims=True)
    return np.divide(q, total, out=np.full_like(q, 1 / len(ids)), where=total > 0)


def measure(y, p, cutoff, pred, classes, normal):
    y, pred = np.asarray(y), np.asarray(pred)
    p = np.asarray(p, dtype=np.float64)
    n = len(classes)
    if y.shape != pred.shape or not np.isin(y, range(n)).all() or not np.isin(pred, range(n)).all():
        raise ValueError("Label arrays do not match taxonomy")
    y_bin = (y != normal).astype(int)
    op = operating_point(y_bin, p, cutoff)
    flag = pred != normal
    if not np.array_equal(flag, p >= cutoff):
        raise ValueError("Class decisions disagree with binary gate")
    c = confusion_matrix(y, pred, labels=range(n))
    per_class = {}
    for j, name in enumerate(classes):
        support, tp = int(c[j].sum()), int(c[j, j])
        denom = support + int(c[:, j].sum())
        per_class[name] = {"support": support, "correct": tp,
                           "recall": tp / support if support else None,
                           "f1": 2 * tp / denom if denom else None,
                           "missed_at_gate": int(c[j, normal]) if j != normal else None}
    return {
        "gate": {**op, "roc_auc": float(roc_auc_score(y_bin, p)),
                 "average_precision": float(average_precision_score(y_bin, p))},
        "multiclass_macro_f1": float(f1_score(y, pred, labels=range(n), average="macro", zero_division=0)),
        "multiclass_mcc": float(matthews_corrcoef(y, pred)),
        "wrong_attack_type": int(((y != normal) & flag & (y != pred)).sum()),
        "confusion": c.tolist(), "classes": per_class,
    }


def load_single(parent, kind, seed, names, rows):
    d = parent / kind / f"seed{seed}"
    run = d / "runs" / f"{kind}_none_all" / f"seed{seed}"
    expected = json.loads((d / "done.json").read_text())
    for f in ("label_map.json", "proba_val_all.npy", "proba_test_all.npy", "metrics.json"):
        if expected.get(f) != file_sha256(run / f):
            raise ValueError(f"Single-stage artifact differs from completed run: {kind}/{f}")
    lm = json.loads((run / "label_map.json").read_text())
    if not lm["all_classes"] or lm["names"] != names or lm["original_ids"] != list(range(len(names))):
        raise ValueError(f"Wrong single-stage label map: {kind}")
    stats = json.loads((run / "metrics.json").read_text())
    scores = tuple(validated_probs(np.load(run / f"proba_{s}_all.npy", allow_pickle=False), n, len(names))
                   for s, n in zip(("val", "test"), rows))
    return scores, expected, stats["training_info"]


def load_second(e2_dir, seed, kind, sample, names, ids):
    job = e2_dir / f"{kind}_{sample}" / f"seed{seed}"
    completed = json.loads((job / "complete.json").read_text())
    if completed["seed"] != seed or completed["model"] != kind or completed["resampling_method"] != sample:
        raise ValueError("Wrong completed E2 run")
    run = job / "runs" / f"{kind}_{sample}" / f"seed{seed}"
    label_map = json.loads((run / "label_map.json").read_text())
    if label_map["all_classes"] or label_map["original_ids"] != ids or label_map["names"] != [names[i] for i in ids]:
        raise ValueError("Wrong attack-only label map")
    if kind == "tabnet":
        from tabnet_model import TabNetModel
        model = TabNetModel.load(run / "model.zip", device="cpu")
        files = ("model.zip", "model.json")
    else:
        import joblib
        # Load only the local checkpoints emitted by the trusted E2 pipeline.
        model = joblib.load(run / "model.joblib")
        files = ("model.joblib",)
        if list(model.classes_) != list(range(len(ids))):
            raise ValueError("Wrong LightGBM output ordering")
    return model, {f: file_sha256(run / f) for f in (*files, "label_map.json")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--e2-root", type=Path, required=True)
    p.add_argument("--run-root", type=Path, required=True, help="Root of matched E3 preparation with manifest.json")
    p.add_argument("--dataset", choices=("nsl-kdd","cicids-2017"), required=True)
    p.add_argument("--kind", choices=("two-tabnet","two-lgbm","single"), required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    a=p.parse_args()
    ds=a.dataset
    e2=json.loads((a.e2_root/"manifest.json").read_text())["datasets"][ds]["data_sha256"]
    prep=json.loads((a.run_root/"manifest.json").read_text())["datasets"][ds]
    if prep["data_sha256"]!=e2 or e2!={f:file_sha256(a.data_dir/f) for f in e2} or a.seed not in prep["seeds"]:
        raise ValueError("E2/E3 preparation manifests do not match these inputs")
    names,normal=load_dataset_meta(a.data_dir)
    _,xv,xt,_,yv,yt=load_artifacts(a.data_dir)
    ids=[i for i in range(len(names)) if i!=normal]
    root=a.run_root/ds
    results={}
    if a.kind=="single":
        for kind in ("tabnet","lgbm"):
            scores, m, info=load_single(root,kind,a.seed,names,(len(yv),len(yt)))
            binary=[np.clip(1-p[:,normal],0,1) for p in scores]
            threshold=select_threshold((yv!=normal).astype(int),binary[0],0.01)
            t=threshold["threshold"]
            ypred=[decisions(bp,t,conditional_attack_scores(full,bp>=t,ids),ids,normal) for bp,full in zip(binary,scores)]
            results[f"single_{kind}"]={"threshold":threshold,"artifacts":m,"training_info":info,
                                      "validation":measure(yv,binary[0],t,ypred[0],names,normal),
                                      "test":measure(yt,binary[1],t,ypred[1],names,normal)}
    else:
        kind=a.kind.removeprefix("two-")
        sample="kmeans_smote" if kind=="tabnet" else "none"
        stage1=root/"stage1"/f"seed{a.seed}"
        m=verify_score_manifest(a.data_dir,stage1)
        binary=[np.load(stage1/f"p_attack_{sp}.npy",allow_pickle=False) for sp in ("val","test")]
        threshold=select_threshold((yv!=normal).astype(int),binary[0],0.01)
        t=threshold["threshold"]
        model, m2=load_second(a.e2_root/ds,a.seed,kind,sample,names,ids)
        parts=[]
        for X,y,bp in ((xv,yv,binary[0]),(xt,yt,binary[1])):
            mask=bp>=t
            q=model.predict_proba(X.iloc[np.flatnonzero(mask)]) if mask.any() else np.empty((0,len(ids)))
            parts.append(measure(y,bp,t,decisions(bp,t,q,ids,normal),names,normal))
        results[f"two_{kind}"]={"threshold":threshold,"stage1":m,"stage2":m2,"validation":parts[0],"test":parts[1]}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.out.with_suffix(".tmp")
    tmp.write_text(json.dumps({"dataset":ds,"seed":a.seed,"classes":names,"results":results},indent=2,allow_nan=False)+"\n")
    tmp.replace(a.out)


if __name__ == "__main__":
    main()
