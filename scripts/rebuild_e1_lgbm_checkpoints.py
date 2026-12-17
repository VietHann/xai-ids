from pathlib import Path
import json, random, hashlib
import joblib
import numpy as np
from All_models import build_and_train_model, load_artifacts, load_dataset_meta
from threshold_audit import select_threshold
from e1_stage1_bench import scores, report_metrics

prepared=Path('.local/runs/cic-seed42/prepared')
bundle=json.loads(Path('.local/runs/cic-seed42/bundle.json').read_text())
class_names,normal_id=load_dataset_meta(prepared)
Xtr,Xva,Xte,ytr,yva,yte=load_artifacts(prepared)
ytr_bin=(np.asarray(ytr)!=normal_id).astype(np.int8)
yva_bin=(np.asarray(yva)!=normal_id).astype(np.int8)
yte_bin=(np.asarray(yte)!=normal_id).astype(np.int8)
outdir=Path('.local/runs/genis-e1-primary-20261217/models');outdir.mkdir(parents=True,exist_ok=True)
keys=('n_normal','n_attack','tn','fp','fn','tp','fpr','fnr','recall','precision','f1','roc_auc','average_precision')
for seed in (42,43,44,45,46):
    expected_path=Path(f'.local/runs/e1-xai-stage1-cicids/cicids-2017/lgbm/seed{seed}.json')
    expected=json.loads(expected_path.read_text())
    if expected.get('seed')!=seed or expected.get('model')!='lgbm': raise SystemExit(f'seed {seed}: unexpected E1 receipt')
    for filename,digest in expected.get('data_sha256',{}).items():
        if bundle.get('files',{}).get(f'prepared/{filename}')!=digest: raise SystemExit(f'seed {seed}: prepared input hash mismatch: {filename}')
    random.seed(seed);np.random.seed(seed)
    model,name,info,train_s=build_and_train_model('lgbm',Xtr,ytr_bin,Xva,yva_bin,n_classes=2,seed=seed,max_epochs=30,patience=5)
    pva=scores(model,name,Xva); cutoff=select_threshold(yva_bin,pva,.01)['threshold']; va=report_metrics(yva_bin,pva,cutoff)
    pte=scores(model,name,Xte); te=report_metrics(yte_bin,pte,cutoff)
    if not np.isclose(cutoff,expected['threshold']['threshold'],rtol=0,atol=1e-15): raise SystemExit(f'seed {seed}: threshold mismatch')
    if int(info.get('best_iteration',-1))!=int(expected['training_info']['best_iteration']): raise SystemExit(f'seed {seed}: best_iteration mismatch')
    for split,got in [('validation',va),('test',te)]:
        ref=expected[split]
        diffs={k:(got[k],ref[k]) for k in keys if not np.isclose(got[k],ref[k],rtol=0,atol=1e-12)}
        print('seed',seed,split,'diffs',diffs,flush=True)
        if diffs: raise SystemExit(f'seed {seed}: {split} metrics mismatch')
    path=outdir/f'lgbm-seed{seed}.joblib';joblib.dump(model,path)
    receipt={'seed':seed,'model':'lgbm','source_e1_receipt_sha256':hashlib.sha256(expected_path.read_bytes()).hexdigest(),'prepared_bundle_sha256':hashlib.sha256(Path('.local/runs/cic-seed42/bundle.json').read_bytes()).hexdigest(),'prepared_meta_sha256':hashlib.sha256((prepared/'meta.json').read_bytes()).hexdigest(),'feature_names':list(Xtr.columns),'threshold':cutoff,'validation':va,'test':te,'training_info':info,'model_path':str(path),'model_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'reconstruction':'same E1 benchmark train/validation split and training function; accepted only after threshold, best_iteration, and validation/test metric parity'}
    (outdir/f'lgbm-seed{seed}.receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print('saved',seed,receipt['model_sha256'],flush=True)
