"""Replay native vs published matched E3 decisions on the exact archived artifacts."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, matthews_corrcoef

from All_models import load_artifacts, load_dataset_meta
from e3_matched_fpr import (conditional_attack_scores, decisions, load_second,
                           load_single, validated_probs)
from threshold_audit import file_sha256

AUDIT = Path(__file__).resolve().parents[1] / "docs/results/e3-matched"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(folder, expected):
    for name, digest in expected.items():
        require(file_sha256(folder / name) == digest, f"Fingerprint mismatch: {folder / name}")


def single_predictions(p, normal, threshold):
    """Native is multiclass argmax, *not* thresholding aggregate attack mass at .5."""
    p = validated_probs(p, len(p), p.shape[1])
    ids = [j for j in range(p.shape[1]) if j != normal]
    bp = 1 - p[:, normal]
    return np.argmax(p, axis=1), decisions(bp, threshold, conditional_attack_scores(p, bp >= threshold, ids), ids, normal)


def metrics(y, pred, names, normal):
    n = len(names)
    require(len(y) and np.asarray(y).shape == pred.shape and
            np.isin(y, range(n)).all() and np.isin(pred, range(n)).all(), "Labels out of range/shape")
    c = confusion_matrix(y, pred, labels=range(n))
    normal_rows = int(c[normal, :].sum())
    attack_rows = len(y) - normal_rows
    require(normal_rows and attack_rows, "Both binary labels required")
    tn = int(c[normal, normal])
    fp, fn = normal_rows - tn, int(c[:, normal].sum()) - tn
    wrong = int(np.sum((y != normal) & (pred != normal) & (y != pred)))
    return dict(rows=len(y), normal=normal_rows, attack=attack_rows, tn=tn, fp=fp, fn=fn, tp=attack_rows-fn,
                fpr=fp/normal_rows, fnr=fn/attack_rows, wrong_attack_type=wrong,
                macro_f1=float(f1_score(y, pred, labels=range(n), average="macro", zero_division=0)),
                mcc=float(matthews_corrcoef(y, pred))), c.tolist()


def replay(args):
    audit = json.loads((AUDIT / "audit.json").read_text())
    with (AUDIT / "metrics.csv").open() as fp:
        published = {(r["dataset"], int(r["seed"]), r["system"], r["split"]): r for r in csv.DictReader(fp)}
    require(len(published) == 80 and len(audit["runs"]) == 40, "Unexpected published accounts")
    out = []
    for ds, data in (("nsl-kdd", args.nsl_data), ("cicids-2017", args.cicids_data)):
        cfg = audit["manifest"]["datasets"][ds]
        verify(data, cfg["data_sha256"])  # Before reading any local pickle
        names, normal = load_dataset_meta(data)
        _, xv, xt, _, yv, yt = load_artifacts(data)
        ids = [j for j in range(len(names)) if j != normal]
        for ref in [r for r in audit["runs"] if r["dataset"] == ds]:
            seed, system = ref["seed"], ref["system"]
            family, kind = system.split("_")
            root = args.runs / ds
            if family == "single":
                folder = root / kind / f"seed{seed}" / "runs" / f"{kind}_none_all" / f"seed{seed}"
                verify(folder, ref["single"])
                (scores, _, _) = load_single(root, kind, seed, names, (len(yv), len(yt)))
                old_native = json.loads((folder / "metrics.json").read_text())
            else:
                stage1 = root / "stage1" / f"seed{seed}"
                verify(stage1,ref["stage1"])
                scores = [np.load(stage1 / f"p_attack_{s}.npy", allow_pickle=False) for s in ("val", "test")]
                sample = "none" if kind == "lgbm" else "kmeans_smote"
                folder = args.e2 / ds / f"{kind}_{sample}" / f"seed{seed}" / "runs" / f"{kind}_{sample}" / f"seed{seed}"
                verify(folder, ref["stage2"])  # Before checkpoint loading
                model, _ = load_second(args.e2 / ds, seed, kind, sample, names, ids)
            val_threshold = float(published[(ds,seed,system,"validation")]["threshold"])
            for split, x, y, p in zip(("validation","test"), (xv,xt), (yv,yt), scores):
                base = published[(ds,seed,system,split)]
                require(float(base["threshold"]) == val_threshold, "Archived cutoff changed between splits")
                if family == "single":
                    native, matched = single_predictions(p, normal, val_threshold)
                    native_cutoff, rule = "", "native_argmax_first"
                else:
                    # Evaluate the model on routed rows only, in original order.
                    def gated(t):
                        mask = p >= t
                        q = model.predict_proba(x.iloc[np.flatnonzero(mask)]) if mask.any() else np.empty((0,len(ids)))
                        return decisions(p, t, q, ids, normal)
                    native, matched = gated(0.5), gated(val_threshold)
                    native_cutoff, rule = 0.5, "p_attack_ge_0.5"
                for policy, pred, t, r in (("native",native,native_cutoff,rule),
                                           ("matched",matched,val_threshold,base["rule"])):
                    m, c = metrics(y, pred, names, normal)
                    if policy == "matched":
                        for k in ("tn","fp","fn","tp","wrong_attack_type"):
                            require(m[k] == int(base[k]), f"Published {k} mismatch: {ds}/{seed}/{system}/{split}")
                        for k in ("fpr","fnr","macro_f1","mcc"):
                            require(np.isclose(m[k],float(base[k]),rtol=0,atol=1e-10), f"Published {k} mismatch")
                        if split == "test":
                            require(c == ref["test_confusion"], "Published matched test confusion mismatch")
                    elif family == "single":
                        require(c == old_native["val" if split=="validation" else split]["confusion_matrix"],
                                "Archived native multiclass confusion mismatch")
                    out.append(dict(dataset=ds,seed=seed,system=system,split=split,policy=policy,rule=r,threshold=t,**m))
    require(len(out) == 160 and len({(r["dataset"],r["seed"],r["system"],r["split"],r["policy"]) for r in out}) == 160,
            "Incomplete or duplicate matrix")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x",newline="") as fp:
        w = csv.DictWriter(fp, list(out[0]),lineterminator="\n")
        w.writeheader(); w.writerows(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("nsl-data","cicids-data","runs","e2","out"):
        p.add_argument("--"+name, type=Path, required=True)
    replay(p.parse_args())
