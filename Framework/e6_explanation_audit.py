"""Pilot E6 on reproducibly sampled, routed NSL-KDD or CICIDS-2017 alerts."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from All_models import load_artifacts, load_dataset_meta
from e2_artifacts import verify_e2_split
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import atomic_write, shap_margin_parts, validate_stage1_schema
from threshold_audit import file_sha256, verify_score_manifest

PREFIXES = ("Protocol_type_", "service_", "flag_")


def nsl_groups(columns):
    groups=[]
    used=set()
    for prefix in PREFIXES:
        found=tuple(j for j,f in enumerate(columns) if f.startswith(prefix))
        if len(found)<2:
            raise ValueError(f"Expected a known NSL one-hot group: {prefix}")
        groups.append(found)
        used.update(found)
    groups.extend((j,) for j in range(len(columns)) if j not in used)
    return groups


def dataset_groups(dataset, meta, frame):
    expected = {"nsl-kdd": "NSL-KDD", "cicids-2017": "CICIDS-2017",
                "simargl2021-public-LABEL": "RoEduNet-SIMARGL2021"}.get(dataset)
    if expected is None:
        raise ValueError(f"Unsupported dataset for E6 feature groups: {dataset}")
    cols = list(frame.columns)
    if (meta.get("dataset") != expected or meta.get("oversample") != "none"
        or cols != meta.get("feature_names") or len(set(cols)) != len(cols)):
        raise ValueError("E6 needs matching metadata and a genuine unresampled train background")
    if dataset == "nsl-kdd":
        return nsl_groups(cols)
    if dataset == "simargl2021-public-LABEL":
        identity = meta.get("source_identity", {})
        if (meta.get("source_schema") != "public-LABEL"
                or identity.get("source_schema") != "public-LABEL"
                or identity.get("source") != "h2020simargl/simargl2021-network-intrusion-detection-dataset"
                or meta.get("normal_class") != "Normal"
                or meta.get("class_names") != ["Normal", "Denial of Service", "Port Scanning"]
                or meta.get("categorical_columns") != ["PROTOCOL_MAP"]):
            raise ValueError("SIMARGL E6 requires the approved public-LABEL three-class metadata")
        categorical = tuple(j for j, name in enumerate(cols) if name.startswith("PROTOCOL_MAP_"))
        protocol_levels = {cols[j] for j in categorical}
        if (len(categorical) not in (4, 5)
                or protocol_levels not in ({"PROTOCOL_MAP_gre", "PROTOCOL_MAP_icmp",
                                            "PROTOCOL_MAP_tcp", "PROTOCOL_MAP_udp"},
                                           {"PROTOCOL_MAP_gre", "PROTOCOL_MAP_icmp",
                                            "PROTOCOL_MAP_ipv6-icmp", "PROTOCOL_MAP_tcp",
                                            "PROTOCOL_MAP_udp"})
                or not all(pd.api.types.is_numeric_dtype(dtype) for dtype in frame.dtypes)):
            raise ValueError("SIMARGL E6 needs a recognized prepared PROTOCOL_MAP one-hot schema")
        groups = [(j,) for j in range(len(cols)) if j not in categorical]
        groups.append(categorical)
        groups.sort(key=lambda group: min(group))
        return groups
    if len(cols) != 15 or meta.get("feature_set") != "top" or meta.get("categorical_columns") != [] or (
        not all(pd.api.types.is_numeric_dtype(dtype) for dtype in frame.dtypes)
    ):
        raise ValueError("Expected 15 prepared numeric CICIDS top features")
    # Singleton features: the donor test does not promise cross-feature coherence.
    return [(j,) for j in range(len(cols))]


def compact_rows(rows, groups):
    rows=np.asarray(rows,dtype=float)
    out=[]
    for inds in groups:
        a=rows[:,inds]
        if len(inds)==1:
            out.append(a[:,0])
        else:
            if not np.isin(a,[0,1]).all() or (a.sum(axis=1)>1).any():
                raise ValueError("Invalid one-hot input")
            out.append(np.where(a.sum(axis=1)>0,1+a.argmax(axis=1),0))
    return np.column_stack(out)


def expand_rows(compact, groups):
    compact=np.asarray(compact,dtype=float)
    if compact.ndim!=2 or compact.shape[1]!=len(groups) or not np.isfinite(compact).all():
        raise ValueError("Expected finite compact feature rows")
    rows=np.empty((len(compact),sum(map(len,groups))),dtype=float)
    for j,inds in enumerate(groups):
        col=compact[:,j]
        if len(inds)==1:
            rows[:,inds[0]]=col
        else:
            if not np.equal(col,np.rint(col)).all() or (col<0).any() or (col>len(inds)).any():
                raise ValueError("Invalid one-hot group category code")
            rows[:,inds]=(col[:,None]==np.arange(1,len(inds)+1)[None,:])
    return rows


def group_magnitudes(weights,groups):
    w=np.abs(np.asarray(weights,dtype=float))
    return np.asarray([w[list(g)].sum() for g in groups])


def top_groups(magnitude,k):
    w=np.asarray(magnitude,dtype=float)
    ranked=np.argsort(-w,kind="stable")
    return [int(j) for j in ranked[:k] if w[j]>0]


def jaccard(left,right):
    a,b=set(left),set(right)
    return len(a&b)/len(a|b) if a or b else None


def donor_replace(row, donor, groups, chosen):
    out=np.asarray(row,dtype=float).copy()
    donor=np.asarray(donor,dtype=float)
    for j in chosen:
        inds=list(groups[j])
        out[inds]=donor[inds]
    return out


def effects(original, row, donors, groups, top, random_order, score):
    if not top:
        return None
    chosen=np.vstack([donor_replace(row,d,groups,top) for d in donors])
    random=np.vstack([donor_replace(row,d,groups,order[:len(top)]) for d,order in zip(donors,random_order)])
    a,b=np.split(np.asarray(score(np.vstack([chosen,random])),dtype=float),2)
    da,db=original-a,original-b
    return {"top_abs_change":float(np.abs(da).mean()),"random_abs_change":float(np.abs(db).mean()),
            "paired_abs_delta":float((np.abs(da)-np.abs(db)).mean()),
            "top_directed_drop":float(da.mean()),"random_directed_drop":float(db.mean())}


def stats(values):
    x=[float(v) for v in values if v is not None and np.isfinite(v)]
    if not x: return {"n":0}
    return {"n":len(x),"mean":float(np.mean(x)),"p50":float(np.percentile(x,50)),
            "p95":float(np.percentile(x,95))}


def sample_routed(y,gated,classes,limit,rng):
    strata={}; chosen=[]
    for i,name in enumerate(classes):
        ids=np.flatnonzero(gated & (y==i))
        selected=np.sort(rng.choice(ids,min(limit,len(ids)),replace=False))
        strata[name]={"routed":int(len(ids)),"sampled":int(len(selected))}
        chosen.extend(selected.tolist())
    return chosen,strata


def lime_weight(exp,label,ndim):
    result=np.zeros(ndim,dtype=float)
    for j,w in exp.local_exp[label]:
        result[int(j)]=float(w)
    return result


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument("--dataset", choices=("nsl-kdd", "cicids-2017"), default="nsl-kdd")
    pa.add_argument("--prepared-dir",type=Path,required=True)
    pa.add_argument("--stage1-dir",type=Path,required=True)
    pa.add_argument("--e2-root",type=Path,required=True)
    pa.add_argument("--out",type=Path,required=True)
    pa.add_argument("--model-seed",type=int,default=42)
    pa.add_argument("--sample-seed",type=int,default=101)
    pa.add_argument("--lime-seeds",type=int,nargs="+",default=[42,43,44])
    pa.add_argument("--per-class",type=int,default=4)
    pa.add_argument("--donors",type=int,default=8)
    pa.add_argument("--top-k",type=int,default=5)
    pa.add_argument("--lime-samples",type=int,default=500)
    pa.add_argument("--background",type=int,default=512)
    a=pa.parse_args()
    if min(a.per_class,a.donors,a.top_k,a.lime_samples,a.background)<1 or len(set(a.lime_seeds))!=len(a.lime_seeds) or len(a.lime_seeds)<3:
        pa.error("Use positive sizes and at least three distinct LIME seeds")
    import joblib
    import shap
    from lime.lime_tabular import LimeTabularExplainer

    ds=a.dataset
    e2=verify_e2_split(a.e2_root,ds,a.prepared_dir)
    s1_manifest=verify_score_manifest(a.prepared_dir,a.stage1_dir)
    names,normal=load_dataset_meta(a.prepared_dir)
    meta=json.loads((a.prepared_dir/"meta.json").read_text())
    xtr,_,xte,_,_,yte=load_artifacts(a.prepared_dir)
    columns=list(xtr.columns)
    groups=dataset_groups(ds,meta,xtr)
    if a.top_k > len(groups):
        pa.error("top-k must not exceed the number of feature groups")
    if list(xte.columns) != columns:
        raise ValueError("Test feature order does not match the validated training schema")
    rng=np.random.default_rng(a.sample_seed)
    base=xtr.iloc[rng.choice(len(xtr),min(a.background,len(xtr)),replace=False)].to_numpy()
    compact=compact_rows(base,groups)
    cat=[j for j,g in enumerate(groups) if len(g)>1]
    dim_names=[columns[g[0]] if len(g)==1 else PREFIXES[j].rstrip("_") for j,g in enumerate(groups)]
    cat_names={j:["unknown",*[columns[k] for k in groups[j]]] for j in cat}
    p=np.load(a.stage1_dir/"p_attack_test.npy",allow_pickle=False)
    if p.shape != (len(xte),) or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Test attack scores are not aligned and finite probabilities")
    threshold=float(json.loads((a.stage1_dir/"threshold.json").read_text())["threshold"])
    picked,strata=sample_routed(yte,p>=threshold,names,a.per_class,rng)
    if not picked or len(base)<a.donors:
        raise ValueError("Insufficient routed alerts or train background")
    x=xte.iloc[picked]
    # Verify checkpoints only from the user-authorized/trusted experiment files.
    s1=joblib.load(a.stage1_dir/"model.joblib")
    validate_stage1_schema(s1, columns)
    ids=[j for j in range(len(names)) if j!=normal]
    attacks=[names[j] for j in ids]
    s2,s2_hashes=load_second(a.e2_root/ds,a.model_seed,"tabnet","kmeans_smote",names,ids)
    def xdf(ar): return pd.DataFrame(ar,columns=columns)
    stage1_score=lambda ar:s1.predict_proba(xdf(ar))[:,1]
    stage2_score=lambda ar:s2.predict_proba(xdf(ar))
    if not np.allclose(stage1_score(x.to_numpy()),p[picked],atol=1e-10,rtol=1e-7):
        raise ValueError("Stage 1 model predictions disagree with cached scores")
    q=validated_probs(s2.predict_proba(x),len(x),len(attacks))
    tree=shap.TreeExplainer(s1.booster_,model_output="raw",feature_perturbation="tree_path_dependent")
    tree.shap_values(x.iloc[:1])
    s2.explain_masks(x.iloc[:1])
    raw_lime={seed:LimeTabularExplainer(base,feature_names=columns,class_names=attacks,random_state=seed)
              for seed in a.lime_seeds}
    group_lime={seed:LimeTabularExplainer(compact,feature_names=dim_names,categorical_features=cat,
                                        categorical_names=cat_names,class_names=attacks,random_state=seed)
                for seed in a.lime_seeds} if cat else {}
    lime_methods=["standard_lime", "grouped_lime"] if cat else ["standard_lime"]
    times={name:[] for name in ("TreeSHAP","masks",*lime_methods)}
    ec={name:[] for name in times}
    ag={name:[] for name in (*lime_methods, *(["standard_vs_grouped"] if cat else []))}
    stab={name:[] for name in lime_methods}
    fidelity={name:[] for name in stab}
    strata_fidelity={name:{c:[] for c in names} for name in stab}
    additivity=[]
    for i,(row_ix,row) in enumerate(zip(picked,x.to_numpy())):
        label=int(np.argmax(q[i])); actual=names[yte[row_ix]]
        row_x=x.iloc[i:i+1]
        donors=base[rng.choice(len(base),a.donors,replace=False)]
        random_order=[rng.permutation(len(groups)) for _ in donors]
        t=perf_counter()
        vv,_,_,err=shap_margin_parts(tree.shap_values(row_x),tree.expected_value,
                                    s1.booster_.predict(row_x,raw_score=True),len(columns))
        times["TreeSHAP"].append((perf_counter()-t)*1000);additivity.append(float(err[0]))
        order1=top_groups(group_magnitudes(vv[0],groups),a.top_k)
        ec["TreeSHAP"].append(effects(p[row_ix],row,donors,groups,order1,random_order,stage1_score))
        t=perf_counter()
        mask=s2.explain_masks(row_x)[0]
        times["masks"].append((perf_counter()-t)*1000)
        order2=top_groups(group_magnitudes(mask,groups),a.top_k)
        direct=lambda ar:stage2_score(ar)[:,label]
        ec["masks"].append(effects(q[i,label],row,donors,groups,order2,random_order,direct))
        c=compact_rows(row.reshape(1,-1),groups)[0]
        runs={name:[] for name in lime_methods}
        for seed in a.lime_seeds:
            variants=[("standard_lime",raw_lime[seed],row,stage2_score)]
            if cat:
                variants.append(("grouped_lime",group_lime[seed],c,lambda ar:stage2_score(expand_rows(ar,groups))))
            for name,expl,input_row,fn in variants:
                begin=perf_counter()
                exp=expl.explain_instance(input_row,fn,labels=(label,),num_features=a.top_k,num_samples=a.lime_samples)
                times[name].append((perf_counter()-begin)*1000)
                w=lime_weight(exp,label,len(input_row))
                top=top_groups(group_magnitudes(w,groups) if name=="standard_lime" else np.abs(w),a.top_k)
                runs[name].append(top)
                fidelity[name].append(float(exp.score))
                strata_fidelity[name][actual].append(float(exp.score))
                ag[name].append(jaccard(order2,top))
                ec[name].append(effects(q[i,label],row,donors,groups,top,random_order,direct))
        for name,rank in runs.items():
            stab[name].extend(jaccard(u,v) for u,v in combinations(rank,2))
        if cat:
            ag["standard_vs_grouped"].extend(jaccard(u,v) for u,v in zip(runs["standard_lime"],runs["grouped_lime"]))
    summary={
        "dataset":meta["dataset"],"model_seed":a.model_seed,"sample_seed":a.sample_seed,
        "lime_seeds":a.lime_seeds,"alerts":len(picked),"by_true_class":strata,
        "sample_policy":"seeded sample of routed test rows per true label, enriched not prevalence-representative",
        "split_scope":"official KDDTest+" if ds=="nsl-kdd" else "CICIDS row split; not capture holdout",
        "gate_threshold":threshold,"background_rows":len(base),"donors_per_alert":a.donors,"top_k":a.top_k,
        "lime_samples":a.lime_samples,"group_count":len(groups),"one_hot_families":[x.rstrip("_") for x in PREFIXES] if cat else [],
        "model_fingerprints":{"stage1_model":file_sha256(a.stage1_dir/"model.joblib"),
                              "stage1_split":s1_manifest,"stage2_artifacts":s2_hashes},
        "stage1_raw_margin_max_additivity_error":max(additivity),
        "fidelity_r2":{n:stats(m) for n,m in fidelity.items()},
        "fidelity_r2_by_true_class":{n:{c:stats(v) for c,v in cs.items()} for n,cs in strata_fidelity.items()},
        "agreement_top_k_jaccard":{n:stats(v) for n,v in ag.items()},
        "stability_top_k_jaccard_seed_pairs":{n:stats(v) for n,v in stab.items()},
        "donor_replacement":{name:{field:stats([j[field] for j in rows if j]) for field in
                    ("top_abs_change","random_abs_change","paired_abs_delta","top_directed_drop","random_directed_drop")}
                    for name,rows in ec.items()},
        "explainer_latency_ms":{n:stats(v) for n,v in times.items()},
        "limitations":[
            "One model seed; selected routed alerts only.",
            ("Donor replacement preserves one-hot groups, not all flow dependencies." if cat else
             "Numeric features are replaced individually from genuine train donors; hybrid rows need not be valid flows."),
            ("Standard LIME may perturb invalid one-hot states; grouped LIME preserves exclusivity but not cross-feature dependencies."
             if cat else "No grouped LIME comparison for numeric CICIDS. LIME perturbations need not obey numeric flow constraints."),
            "R2 is local surrogate fidelity on perturbations, not causal or end-to-end validation.",
            "One CPU benchmark; no model load or file I/O in latency.",
        ],
    }
    atomic_write(a.out,json.dumps(summary,indent=2,allow_nan=False,ensure_ascii=False)+"\n")
    print(json.dumps({"alerts":len(picked),"fidelity":summary["fidelity_r2"],"stability":summary["stability_top_k_jaccard_seed_pairs"]}))


if __name__=="__main__":
    main()
