"""Evaluate local Stage 2 explanations on unmodified validation feature vectors (offline)."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import hashlib
import json
import warnings
from pathlib import Path
from time import perf_counter
from importlib.metadata import version

import numpy as np
import pandas as pd

from All_models import load_dataset_meta
from e2_artifacts import verify_e2_split
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import atomic_write
from e6_explanation_audit import (compact_rows, dataset_groups, expand_rows, group_magnitudes,
                                  effects, jaccard, lime_weight, sample_routed, top_groups)
from e6_deletion_faithfulness import deletion_faithfulness, training_reference
from threshold_audit import file_sha256, verify_score_manifest, select_threshold

FIELDS = ("mae", "constant_mae", "advantage", "neighbor_score_range", "anchor_abs_err",
          "synthetic_fit_r2", "out_of_bounds_rate", "mask_agreement", "latency_ms",
          "donor_top_abs_change", "donor_random_abs_change", "donor_paired_abs_delta",
          "donor_top_directed_drop", "donor_random_directed_drop")


def summary(values):
    a = np.asarray([v for v in values if v is not None], dtype=float)
    if not np.isfinite(a).all():
        raise ValueError("Non-finite audit measurement")
    return ({"n":len(a), "mean":float(a.mean()), "median":float(np.median(a)),
             "p95":float(np.percentile(a,95))} if len(a) else {"n":0})


def train_scale(base):
    q25,q75 = np.percentile(base,[25,75],axis=0)
    # Fall back to full training-background span for a mostly-constant coordinate.
    span = np.ptp(base,axis=0)
    return np.where(q75>q25,q75-q25,np.where(span>0,span,1.))


def nearest(pool, anchor, cat, scale, k):
    """Order by robust clipped L1 over semantic groups; ties retain pool order."""
    pool,anchor,scale=map(np.asarray,(pool,anchor,scale))
    if (pool.ndim!=2 or anchor.shape!=(pool.shape[1],) or scale.shape!=anchor.shape or k < 1
            or not np.isfinite(pool).all() or not np.isfinite(anchor).all() or
            not np.isfinite(scale).all() or not (scale>0).all()):
        raise ValueError("Invalid neighborhood coordinates or scale")
    d=np.minimum(np.abs(pool-anchor)/scale,1.)
    if cat:
        d[:,cat] = pool[:,cat] != anchor[cat]
    dist=d.mean(axis=1)
    valid=np.flatnonzero(np.any(pool!=anchor,axis=1))  # exclude exact self/duplicate
    order=valid[np.argsort(dist[valid],kind="stable")[:k]]
    if len(order)!=k:
        raise ValueError("Too few distinct real validation neighbors")
    return order,dist[order]


def unique_pool(candidates):
    _,first=np.unique(candidates,axis=0,return_index=True)
    return np.sort(first)


def vector_bytes(x):
    x=np.array(x,dtype="<f8",copy=True,order="C")
    if x.ndim!=2 or not np.isfinite(x).all():
        raise ValueError("Nonfinite or malformed vector key")
    x[x==0]=0.
    return x.view(np.dtype((np.void,x.shape[1]*8))).ravel()


def in_training(points, train, groups):
    """Exact equality after compact grouping and signed-zero canonicalization; no published keys."""
    query,inv=np.unique(vector_bytes(points),return_inverse=True)
    hit=np.zeros(len(query),dtype=bool)
    for start in range(0,len(train),8192):
        keys=vector_bytes(compact_rows(train.iloc[start:start+8192].to_numpy(),groups))
        idx=np.searchsorted(query,keys).clip(0,len(query)-1)
        hit[idx[query[idx]==keys]]=True
    return hit[inv]


def surrogate_values(expl, exp, target, anchor, x):
    """LimeTabularExplainer with quartile discretization, including categorical codes."""
    if expl.discretizer is None or not np.all(expl.scaler.mean_==0) or not np.all(expl.scaler.scale_==1):
        raise ValueError("Unsupported LIME basis")
    indicators=expl.discretizer.discretize(x)==expl.discretizer.discretize(anchor)
    w=lime_weight(exp,target,len(anchor))
    intercept=float(exp.intercept[target])
    anchor_guess=intercept+w.sum()
    if not np.isclose(anchor_guess,np.asarray(exp.local_pred).item(),rtol=1e-7,atol=1e-9):
        raise ValueError("LIME anchor reconstruction failed")
    return intercept+indicators@w, anchor_guess, w


def score_surrogate(pred, truth, anchor_pred, q0):
    pred,truth=np.asarray(pred,dtype=float),np.asarray(truth,dtype=float)
    if pred.shape!=truth.shape or pred.ndim!=1 or not len(pred) or not np.isfinite(pred).all():
        raise ValueError("Invalid surrogate scores")
    if not np.isfinite(truth).all() or not ((0<=truth)&(truth<=1)).all():
        raise ValueError("Invalid target probabilities")
    mae=float(np.mean(np.abs(pred-truth)))
    constant=float(np.mean(np.abs(q0-truth)))
    return dict(mae=mae,constant_mae=constant,advantage=constant-mae,
                neighbor_score_range=float(np.ptp(truth)),anchor_abs_err=float(abs(anchor_pred-q0)),
                out_of_bounds_rate=float(np.mean((pred<0)|(pred>1))))


def summarize_records(recs):
    return {f:summary(r[f] for r in recs) for f in FIELDS}


def summarize_deletion_records(recs):
    if not recs or any(set(record) != set(recs[0]) for record in recs):
        raise ValueError("Deletion rows must have a consistent non-empty metric inventory")
    return {field:summary(record[field] for record in recs) for field in recs[0]}


def gate_ids(a, yv, yt, normal):
    gate=a.stage1_dir
    metrics=json.loads((gate/"metrics.json").read_text())
    if metrics["seed"]!=42:
        raise ValueError("Use the predeclared reference gate, seed 42")
    verify_score_manifest(a.prepared_dir,gate)
    done_path=gate/"done.json"
    if done_path.is_file():
        done=json.loads(done_path.read_text())
        for f in ("threshold.json","score_manifest.json","p_attack_val.npy","p_attack_test.npy"):
            if done.get(f)!=file_sha256(gate/f):
                raise ValueError("Reference gate artifacts do not match completion record")
        provenance={"kind":"e1-done-receipt","done_sha256":file_sha256(done_path)}
    else:
        # Core binds the same score files through bundle.json instead of E1's done.json.
        from nsl_core import verify_bundle
        bundle=gate.parents[3]
        if verify_bundle(bundle,a.dataset)!=42:
            raise ValueError("Reference Core gate bundle did not verify as model seed 42")
        provenance={"kind":"core-bundle","bundle_json_sha256":file_sha256(bundle/"bundle.json")}
    provenance.update({"score_manifest_sha256":file_sha256(gate/"score_manifest.json"),
                       "p_attack_val_sha256":file_sha256(gate/"p_attack_val.npy"),
                       "p_attack_test_sha256":file_sha256(gate/"p_attack_test.npy")})
    pv,pt=(np.load(gate/f"p_attack_{split}.npy",allow_pickle=False) for split in ("val","test"))
    t=json.loads((gate/"threshold.json").read_text())["threshold"]
    if (pt.shape!=(len(yt),) or pv.shape!=(len(yv),) or not np.isfinite(pt).all()
            or not ((0<=pt)&(pt<=1)).all() or select_threshold((yv!=normal).astype(int),pv,0.01)["threshold"]!=t):
        raise ValueError("Invalid reference routing / cutoff")
    return (pv>=t,pt>=t,t,provenance)


def stage2_bundle_paths(root, dataset, seed):
    """Resolve the current local Core bundle layout without guessing model files."""
    prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}.get(dataset)
    if prefix is None:
        raise ValueError(f"Unsupported dataset for Core bundle lookup: {dataset}")
    bundle = Path(root) / f"{prefix}{seed}"
    e2_dir = bundle / "experiment" / dataset
    run = e2_dir / "tabnet_kmeans_smote" / f"seed{seed}" / "runs" / "tabnet_kmeans_smote" / f"seed{seed}"
    return bundle, e2_dir, run


def audit(a):
    from lime.lime_tabular import LimeTabularExplainer
    import torch
    torch.set_num_threads(1)
    if a.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but no CUDA device is available")
    expected=verify_e2_split(a.e2_root,a.dataset,a.prepared_dir)
    names,normal=load_dataset_meta(a.prepared_dir)
    # Load trusted local prepared files after checking the recorded E2 hashes.
    # In an audit, do not silently reindex or fill dropped columns.
    xt,xv,xe=(pd.read_pickle(a.prepared_dir/f"X_{part}.pkl") for part in ("train","val","test"))
    yv,ye=(np.asarray(pd.read_pickle(a.prepared_dir/f"Y_{part}.pkl")) for part in ("val","test"))
    for labels,df in ((yv,xv),(ye,xe)):
        if (labels.shape!=(len(df),) or labels.dtype.kind not in "iu" or
                not ((labels>=0)&(labels<len(names))).all()):
            raise ValueError("Need aligned integer label ids")
    cols=list(xt.columns)
    if any(list(f.columns)!=cols for f in [xv,xe]):
        raise ValueError("Frame column mismatch")
    groups=dataset_groups(a.dataset,json.loads((a.prepared_dir/"meta.json").read_text()),xt)
    if a.top_k>len(groups):
        raise ValueError("Top-k too large")
    cat=[i for i,g in enumerate(groups) if len(g)>1]
    ids=[i for i in range(len(names)) if i!=normal]
    atac=[names[i] for i in ids]
    routed_val,routed_test,t,gate_hashes=gate_ids(a,yv,ye,normal)
    sample_rng,pool_rng,bg_rng=(np.random.default_rng(s) for s in np.random.SeedSequence(a.sample_seed).spawn(3))
    anchor_ids,strata=sample_routed(ye,routed_test,names,a.per_class,sample_rng)
    if not anchor_ids:
        raise ValueError("No routed test anchors")
    true_names=[names[i] for i in ye[anchor_ids]]
    v_ids=np.flatnonzero(routed_val)
    v_ids=pool_rng.permutation(v_ids)[:a.pool_cap]
    base=xt.iloc[bg_rng.choice(len(xt),min(a.background,len(xt)),replace=False)].to_numpy(dtype=float)
    compact_base=compact_rows(base,groups)
    compact_train=compact_rows(xt.to_numpy(dtype=float),groups)
    deletion_reference=training_reference(compact_train,groups)
    anchors=xe.iloc[anchor_ids].to_numpy(dtype=float)
    compact_anchor=compact_rows(anchors,groups)
    pool=xv.iloc[v_ids].to_numpy(dtype=float)
    cp=compact_rows(pool,groups); keep=unique_pool(cp); pool,cp=pool[keep],cp[keep]
    scales=train_scale(compact_base)
    knn=[nearest(cp,row,cat,scales,a.neighbors) for row in compact_anchor]
    nidx=np.stack([r[0] for r in knn])
    if a.donors > a.neighbors:
        raise ValueError("Donor count cannot exceed the real-neighbor count")
    donor_rng=np.random.default_rng(a.sample_seed + 1009)
    donor_indices=[donor_rng.choice(ids,size=a.donors,replace=False) for ids in nidx]
    random_orders=[[donor_rng.permutation(len(groups)) for _ in range(a.donors)] for _ in nidx]
    used,inv,reuse=np.unique(nidx.ravel(),return_inverse=True,return_counts=True)
    flags=in_training(np.vstack([compact_anchor,cp[used]]),xt,groups)
    seen_anchor=flags[:len(anchors)]
    seen_neighbors=flags[len(anchors):][inv].reshape(nidx.shape)
    novel=(~seen_anchor[:,None]) & (~seen_neighbors)
    overlap={"unique_anchor_vectors":len(np.unique(vector_bytes(compact_anchor))),
             "anchors_seen_in_train":int(seen_anchor.sum()),"unique_neighbors_used":len(used),
             "unique_neighbors_seen_in_train":int(flags[len(anchors):].sum()),
             "neighbor_assignments":int(nidx.size),"max_anchors_sharing_one_neighbor":int(reuse.max()),
             "novel_sensitivity_anchors":int(novel.any(axis=1).sum()),
             "novel_sensitivity_assignments":int(novel.sum())}
    variants=["standard","grouped"] if cat else ["standard"]
    hashes={}; seeds={}; all_ranks=defaultdict(list)
    group_names=[f"group_{i}" for i in range(len(groups))]
    for ms in a.model_seeds:
        if a.core_bundles_root is None:
            model_dir=a.e2_root/a.dataset/"tabnet_kmeans_smote"/f"seed{ms}"/"runs"/"tabnet_kmeans_smote"/f"seed{ms}"
            model,h=load_second(a.e2_root/a.dataset,ms,"tabnet","kmeans_smote",names,ids,
                                extra_files=("test_proba.npy",),device=a.device)
        else:
            bundle, e2_dir, model_dir=stage2_bundle_paths(a.core_bundles_root,a.dataset,ms)
            model,h=load_second(e2_dir,ms,"tabnet","kmeans_smote",names,ids,
                                legacy_bundle=bundle,extra_files=("test_proba.npy",),device=a.device)
        model_meta=json.loads((model_dir/"model.json").read_text())
        if model_meta["seed"]!=ms or model_meta["feature_names"]!=cols:
            raise ValueError("Stage 2 model seed or columns mismatch")
        oracle=np.load(model_dir/"test_proba.npy",mmap_mode="r",allow_pickle=False)
        if oracle.shape!=(int((ye!=normal).sum()),len(ids)):
            raise ValueError("Invalid archived attack-only probability table")
        hashes[ms]=h
        def inference(x):
            return validated_probs(model.predict_proba(pd.DataFrame(x,columns=cols)),len(x),len(ids))
        probs=inference(anchors); targets=probs.argmax(axis=1)
        true_attack=ye[anchor_ids]!=normal
        positions=np.cumsum(ye!=normal)[anchor_ids]-1
        if not true_attack.any() or not np.allclose(probs[true_attack],oracle[positions[true_attack]],rtol=1e-4,atol=1e-5):
            raise ValueError("Reloaded TabNet scores disagree with the archived attack-only test run")
        # Model evaluated on genuine validation rows, not perturbed copies. Deduplicate inference only.
        local_probs=inference(pool[used])[inv].reshape(len(anchors),a.neighbors,len(ids))
        mask=np.asarray(model.explain_masks(pd.DataFrame(anchors,columns=cols)))
        if mask.shape!=anchors.shape or not np.isfinite(mask).all():
            raise ValueError("Invalid mask output")
        rankings=[top_groups(group_magnitudes(row,groups),a.top_k) for row in mask]
        mask_deletion=[]
        for i,target in enumerate(targets):
            score_target=lambda compact, target=target: inference(expand_rows(compact,groups))[:,int(target)]
            mask_deletion.append(deletion_faithfulness(
                compact_anchor[i],rankings[i],deletion_reference,score_target,
                seed=a.sample_seed+ms*100003+int(anchor_ids[i])))
        seed_report={}
        for method in variants:
            records=[]; stability=[]; top_for_compare=[]; warning_counts=Counter(); novel_adv=[]
            grouped=method=="grouped"
            context=compact_base if grouped else base
            explainers={ls:LimeTabularExplainer(context,feature_names=group_names if grouped else cols,
                        categorical_features=cat if grouped else None,class_names=atac,random_state=ls)
                        for ls in a.lime_seeds}
            predict=(lambda x:inference(expand_rows(x,groups))) if grouped else inference
            lime_deletion=[]
            for i,target in enumerate(targets):
                row=compact_anchor[i] if grouped else anchors[i]
                neighbors=(cp if grouped else pool)[nidx[i]]
                # Match seeds, order of rows, and neighborhoods across all trained model seeds.
                per_anchor=[]; ranks=[]; novel_values=[]; delete_values=[]
                for ls,expl in explainers.items():
                    begin=perf_counter()
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always")
                        exp=expl.explain_instance(row,predict,labels=(int(target),),num_features=a.top_k,
                                                  num_samples=a.lime_samples)
                    warning_counts.update(w.category.__name__ for w in caught)
                    latency=(perf_counter()-begin)*1000
                    lval,l0,w=surrogate_values(expl,exp,int(target),row,neighbors)
                    ranked=top_groups(np.abs(w) if grouped else group_magnitudes(w,groups),a.top_k)
                    ranks.append(ranked)
                    score_target=lambda compact, target=target: inference(expand_rows(compact,groups))[:,int(target)]
                    delete_values.append(deletion_faithfulness(
                        compact_anchor[i],ranked,deletion_reference,score_target,
                        seed=a.sample_seed+ms*100003+int(anchor_ids[i])))
                    r=score_surrogate(lval,local_probs[i,:,target],l0,probs[i,target])
                    def fixed_target(x):
                        return inference(x)[:,target]
                    donor_effect=effects(probs[i,target],anchors[i],pool[donor_indices[i]],groups,
                                         ranked,random_orders[i],fixed_target)
                    for key in ("top_abs_change","random_abs_change","paired_abs_delta",
                                "top_directed_drop","random_directed_drop"):
                        r[f"donor_{key}"]=donor_effect[key] if donor_effect is not None else None
                    if novel[i].any():
                        keep=novel[i]
                        novel_values.append(score_surrogate(lval[keep],local_probs[i,keep,target],l0,
                                                            probs[i,target])["advantage"])
                    r.update(synthetic_fit_r2=float(exp.score),mask_agreement=jaccard(ranked,rankings[i]),
                             latency_ms=latency)
                    per_anchor.append(r)
                # Equal weight per anchor, not three independent test alerts.
                records.append({f:summary(r[f] for r in per_anchor).get("mean") for f in FIELDS})
                lime_deletion.append({key:float(np.mean([item[key] for item in delete_values]))
                                      for key in delete_values[0]})
                stab=summary(jaccard(u,v) for u,v in combinations(ranks,2)).get("mean")
                stability.append(stab); top_for_compare.append(ranks[0])
                if novel_values:
                    novel_adv.append(float(np.mean(novel_values)))
            all_ranks[method].append((targets.copy(),top_for_compare))
            per_class={name:summarize_records([r for r,n in zip(records,true_names) if n==name]) for name in names}
            by_target={name:summarize_records([r for r,k in zip(records,targets) if k==j])
                       for j,name in enumerate(atac)}
            seed_report[method]={"overall":summarize_records(records),"by_true_class":per_class,
                    "by_predicted_attack":by_target,"novel_sensitivity_advantage":summary(novel_adv),
                    "within_model_lime_seed_topk_jaccard":summary(stability),
                    "deletion_faithfulness": {
                        "lime_mean_over_explainer_seeds_per_anchor": {
                            "overall": summarize_deletion_records(lime_deletion),
                            "by_true_class": {name:summarize_deletion_records([r for r,label in zip(lime_deletion,true_names) if label==name])
                                              for name in names if name in true_names}},
                        "reference": "numeric feature median and grouped one-hot mode computed from all training rows",
                        "random_repeats_per_anchor_and_k": 20,
                        "interpretation": "feature ablation on real test anchors; hybrid rows are not asserted to be valid network flows",
                    },
                    "warning_counts":dict(warning_counts), "anchors_constant_lower_mae":sum(r["advantage"]<0 for r in records)}
        seeds[ms]={"methods":seed_report,
                   "mask_deletion_faithfulness": {
                       "overall":summarize_deletion_records(mask_deletion),
                       "by_true_class":{name:summarize_deletion_records([r for r,label in zip(mask_deletion,true_names) if label==name])
                                        for name in names if name in true_names},
                       "reference":"numeric feature median and grouped one-hot mode computed from all training rows",
                       "reference_sha256":__import__("hashlib").sha256(deletion_reference.astype("<f8").tobytes()).hexdigest(),
                       "random_repeats_per_anchor_and_k":20,
                       "interpretation":"feature ablation on real test anchors; hybrid rows are not asserted to be valid network flows",
                   },
                   "target_class_counts":dict(zip(atac,np.bincount(targets,minlength=len(ids)).tolist()))}
        print(f"{a.dataset}: completed model seed {ms} on {len(anchor_ids)} test alerts",flush=True)
    cross={}
    for method,models in all_ranks.items():
        agree=[]; pairs=0
        for (ta,ra),(tb,rb) in combinations(models,2):
            pairs+=len(ta)
            agree.extend(jaccard(u,v) for i,(u,v) in enumerate(zip(ra,rb)) if ta[i]==tb[i])
        cross[method]={"anchor_model_pairs":pairs,"same_target_pairs":len(agree),"topk_jaccard_same_target":summary(agree)}
    return {"dataset":a.dataset,"schema_version":3,"scope":"Stage 2 on test alerts routed by the fixed reference gate",
            "test_scope":"official KDDTest+" if a.dataset=="nsl-kdd" else "CICIDS2017 randomized row split, not day holdout",
            "stage2_artifact_source":"per-seed Core bundle with verified bundle manifest" if a.core_bundles_root is not None else "E2 experiment root",
            "reference_gate_seed":42,"reference_gate_threshold":t,"anchor_strata":strata,"anchors":len(anchor_ids),"validation_routed":int(sum(routed_val)),
            "validation_examined":len(v_ids),"validation_pool_distinct":len(cp),"neighbors_per_anchor":a.neighbors,
            "vector_overlap":overlap,"per_anchor_furthest_neighbor_distance":summary(max(v[1]) for v in knn),
            "background_rows":len(base),"sample_seed":a.sample_seed,"lime_seeds":a.lime_seeds,
            "deletion_reference_rows":int(len(xt)),
            "deletion_reference_sha256":hashlib.sha256(deletion_reference.astype("<f8").tobytes()).hexdigest(),
            "deletion_k_values":[1,3,5],"deletion_random_repeats":20,
            "lime_samples":a.lime_samples,"top_k":a.top_k,"donors_per_anchor":a.donors,
            "donor_source":"nearest genuine routed validation neighbors; substitutions can violate cross-feature constraints",
            "model_seeds":a.model_seeds,"inference_device":a.device,
            "accelerator":torch.cuda.get_device_name(0) if a.device=="cuda" else "CPU",
            "models":seeds,
            "cross_model_first_lime_seed":cross,"reference_gate_provenance":gate_hashes,
            "source_split_sha256":expected,"stage2_sha256":hashes,
            "versions":{p:version(p) for p in ("lime","pytorch-tabnet","torch","numpy","pandas","scikit-learn")},
            "runner_sha256":file_sha256(Path(__file__))}


def source_fingerprints():
    files=("e6_real_neighbors.py","e6_explanation_audit.py","e3_matched_fpr.py",
           "e5_explain_alerts.py","threshold_audit.py","All_models.py","tabnet_model.py",
           "e6_deletion_faithfulness.py")
    return {f:file_sha256(Path(__file__).resolve().parent/f) for f in files}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",choices=("nsl-kdd","cicids-2017"),required=True)
    for f in ("prepared-dir","stage1-dir","e2-root","out"):
        p.add_argument("--"+f,type=Path,required=True)
    p.add_argument("--core-bundles-root",type=Path,default=None,
                   help="Optional local root containing nsl-seed42..46 or cic-seed42..46 Core bundles")
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu",
                   help="TabNet inference device; CUDA requires a visible GPU")
    for f,v in (("per-class",6),("neighbors",24),("donors",8),("pool-cap",8192),("background",512),("lime-samples",500),
                 ("top-k",5),("sample-seed",101)):
        p.add_argument("--"+f,type=int,default=v)
    p.add_argument("--model-seeds",type=int,nargs="+",default=[42,43,44,45,46])
    p.add_argument("--lime-seeds",type=int,nargs="+",default=[42,43,44])
    a=p.parse_args()
    for name in ("prepared_dir", "stage1_dir", "e2_root", "core_bundles_root", "out"):
        value=getattr(a,name)
        if value is not None:
            setattr(a,name,value.resolve())
    if (min(a.per_class,a.neighbors,a.donors,a.pool_cap,a.background,a.lime_samples,a.top_k)<1 or a.sample_seed<0
            or any(len(set(v))!=len(v) or len(v)<2 for v in (a.model_seeds,a.lime_seeds))):
        p.error("Need positive sizes and at least two distinct seeds on each axis")
    if a.out.exists():
        p.error("Output exists; choose a new path")
    initial=source_fingerprints()
    out=audit(a)
    if initial!=source_fingerprints() or out["runner_sha256"]!=initial["e6_real_neighbors.py"]:
        raise RuntimeError("Audit source changed during execution; discard run")
    out["source_files_sha256"]=initial
    atomic_write(a.out,json.dumps(out,allow_nan=False,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":
    main()
