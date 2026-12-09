"""E4: assess a Stage 2 low-confidence review flag, without suppressing alerts."""
import argparse
import json
from pathlib import Path

import numpy as np

from All_models import load_artifacts, load_dataset_meta
from e3_matched_fpr import load_second, validated_probs
from threshold_audit import DEFAULT_BUDGETS, file_sha256, operating_point, select_threshold, verify_score_manifest

REVIEW_FRACTIONS=(0.10,0.25,0.50)


def cutoff_for_review(confidence, fraction):
    """Use validation alert capacity; keep tied scores together."""
    conf=np.asarray(confidence,dtype=np.float64)
    if conf.ndim!=1 or not np.isfinite(conf).all() or np.any((conf<0)|(conf>1)):
        raise ValueError("Expected finite confidences in [0, 1]")
    if not 0<=fraction<=1:
        raise ValueError("Review fraction must be in [0, 1]")
    allowed=int(np.floor(len(conf)*fraction))
    if allowed<=0:
        return None
    scores,count=np.unique(conf,return_counts=True)
    pick=np.flatnonzero(np.cumsum(count)<=allowed)
    return float(scores[pick[-1]]) if len(pick) else None


def flag_metrics(confidence, false_alarm, assigned, names, cutoff):
    conf,f=np.asarray(confidence,dtype=np.float64),np.asarray(false_alarm,dtype=bool)
    label=np.asarray(assigned,dtype=int)
    if conf.ndim!=1 or f.shape!=conf.shape or label.shape!=conf.shape:
        raise ValueError("Alert metadata is not aligned")
    if not np.isfinite(conf).all() or np.any((conf<0)|(conf>1)) or not np.isin(label,range(len(names))).all():
        raise ValueError("Invalid metadata for routed alerts")
    review=conf<=cutoff if cutoff is not None else np.zeros(len(conf),dtype=bool)
    if cutoff is not None and not 0<=cutoff<=1: raise ValueError("Invalid review cutoff")
    n, flagged, fp, reviewed_fp=int(len(conf)),int(review.sum()),int(f.sum()),int((f&review).sum())
    precision=reviewed_fp/flagged if flagged else None
    baseline=fp/n if n else None
    return {"alerts":n,"false_alarms":fp,"flagged":flagged,"flagged_false_alarms":reviewed_fp,
            "fraction_reviewed":flagged/n if n else None,"precision":precision,
            "recall":reviewed_fp/fp if fp else None,"baseline_false_alarm_rate":baseline,
            "precision_enrichment":precision/baseline if precision is not None and baseline else None,
            "false_alarms_by_assigned_type":{name:int((f&(label==j)).sum()) for j,name in enumerate(names)},
            "flagged_false_alarms_by_type":{name:int((f&review&(label==j)).sum()) for j,name in enumerate(names)}}


def gate_sweep(yv,yt,pv,pt,names,normal):
    rows=[]
    yb=(yv!=normal).astype(int)
    for budget in DEFAULT_BUDGETS:
        gate=select_threshold(yb,pv,budget)
        t=gate['threshold']
        row={"gate":gate,"test":operating_point((yt!=normal).astype(int),pt,t),"classes":{}}
        for split,y,pred in [('validation',yv,pv),('test',yt,pt)]:
            miss=pred<t
            row["classes"][split]={}
            for j,n in enumerate(names):
                if j==normal: continue
                sel=y==j; size=int(sel.sum()); c=int((sel&miss).sum())
                row["classes"][split][n]={"support":size,"missed":c,"fnr":c/size if size else None}
        rows.append(row)
    return rows


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument("--data-dir",type=Path,required=True)
    pa.add_argument("--stage1-dir",type=Path,required=True)
    pa.add_argument("--e2-root",type=Path,required=True)
    pa.add_argument("--dataset",choices=("nsl-kdd","cicids-2017"),required=True)
    pa.add_argument("--seed",type=int,required=True)
    pa.add_argument("--out",type=Path,required=True)
    a=pa.parse_args()
    sp=json.loads((a.e2_root/"manifest.json").read_text())["datasets"][a.dataset]["data_sha256"]
    if sp!={f:file_sha256(a.data_dir/f) for f in sp}: raise ValueError("E2 split fingerprint differs")
    verify_score_manifest(a.data_dir,a.stage1_dir)
    names,normal=load_dataset_meta(a.data_dir)
    _,xv,xt,_,yv,yt=load_artifacts(a.data_dir)
    pv,pt=(np.load(a.stage1_dir/f"p_attack_{s}.npy",allow_pickle=False) for s in ("val","test"))
    gate=select_threshold((yv!=normal).astype(int),pv,.01)
    ids=[i for i in range(len(names)) if i!=normal]; attack_names=[names[i] for i in ids]
    model, artifacts=load_second(a.e2_root/a.dataset,a.seed,"tabnet","kmeans_smote",names,ids)
    alert_data=[]
    for X,y,p in ((xv,yv,pv),(xt,yt,pt)):
        flag=p>=gate["threshold"]; count=int(flag.sum())
        q=validated_probs(model.predict_proba(X.iloc[np.flatnonzero(flag)]),count,len(ids)) if count else np.empty((0,len(ids)))
        alert_data.append((q.max(axis=1),y[flag]==normal,q.argmax(axis=1)))
    rows=[]
    for frac in REVIEW_FRACTIONS:
        cut=cutoff_for_review(alert_data[0][0],frac)
        rows.append({"review_fraction_target_validation":frac,"cutoff":cut,
                     "validation":flag_metrics(*alert_data[0],attack_names,cut),
                     "test":flag_metrics(*alert_data[1],attack_names,cut)})
    report={"dataset":a.dataset,"seed":a.seed,"selection_split":"validation","stage2":artifacts,
            "gate":gate,"review_flag":rows,"gate_sweep":gate_sweep(yv,yt,pv,pt,names,normal)}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    tmp.replace(a.out)


if __name__=="__main__":
    main()
