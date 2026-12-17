import json,hashlib,statistics,time
from pathlib import Path
from collections import Counter
import joblib,numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score
from genis_cfm_join import E1_15_TARGET_FEATURES,sha256
base=Path('.local/runs/genis-multicapture-20261217')
mapdir=base/'mapped-e1-15'
models=Path('.local/runs/genis-e1-primary-20261217/models')
transform_path=Path('.local/runs/cic-seed42/cic-transform.json')
transform=json.loads(transform_path.read_text())
bundle=json.loads(Path('.local/runs/cic-seed42/bundle.json').read_text())
if bundle.get('files',{}).get('cic-transform.json')!=sha256(transform_path): raise ValueError('Source transform is not bound by the prepared-data bundle')
scales=np.asarray(transform['scale'],dtype=np.float32)
if transform['feature_names']!=list(E1_15_TARGET_FEATURES) or len(scales)!=15: raise ValueError('Source transform feature order mismatch')
receipts={s:json.loads(Path(f'.local/runs/e1-xai-stage1-cicids/cicids-2017/lgbm/seed{s}.json').read_text()) for s in (42,43,44,45,46)}
all_results=[]
for join_path in sorted(mapdir.glob('*.json')):
 join=json.loads(join_path.read_text()); csvpath=mapdir/join_path.name.replace('.json','.csv')
 df=pd.read_csv(csvpath)
 if list(df.columns[:15])!=list(E1_15_TARGET_FEATURES): raise ValueError('Mapped 15-feature order mismatch')
 X=df[list(E1_15_TARGET_FEATURES)].to_numpy(dtype=np.float32)/scales
 if not np.isfinite(X).all(): raise ValueError('Nonfinite or overflow target features')
 y=(df['label'].to_numpy()=='Malicious').astype(np.uint8); details=df['detail_label'].to_numpy(dtype=object)
 if set(np.unique(y))!={0,1}: raise ValueError('Missing target class')
 item={'capture_id':join['label_alignment']['attack_capture_id'],'join_receipt':join_path.name,'join_sha256':sha256(join_path),'mapped_csv_sha256':sha256(csvpath),'support':{'Benign':int((y==0).sum()),'Malicious':int(y.sum())},'per_seed':[]}
 for seed in (42,43,44,45,46):
  modelpath=models/f'lgbm-seed{seed}.joblib'; rec=json.loads((models/f'lgbm-seed{seed}.receipt.json').read_text())
  if sha256(modelpath)!=rec['model_sha256'] or rec['source_e1_receipt_sha256']!=sha256(Path(f'.local/runs/e1-xai-stage1-cicids/cicids-2017/lgbm/seed{seed}.json')): raise ValueError('Reconstructed E1 model or source receipt hash mismatch')
  model=joblib.load(modelpath); threshold=float(receipts[seed]['threshold']['threshold'])
  if list(model.feature_names_in_)!=[name.replace(' ','_') for name in E1_15_TARGET_FEATURES]: raise ValueError('Reconstructed model feature order mismatch')
  if not np.isclose(threshold,rec['threshold'],rtol=0,atol=1e-15): raise ValueError('Reconstructed E1 threshold mismatch')
  t=time.perf_counter(); score=model.predict_proba(X)[:,1]; sec=time.perf_counter()-t
  alert=score>=threshold; benign=y==0; attack=y==1
  tn=int(np.count_nonzero(benign&~alert));fp=int(np.count_nonzero(benign&alert));fn=int(np.count_nonzero(attack&~alert));tp=int(np.count_nonzero(attack&alert))
  per_detail={}
  for detail in sorted(set(details)):
   m=details==detail; support=int(m.sum()); missed=int(np.count_nonzero(m&~alert))
   per_detail[detail]={'support':support,'fn':missed,'fnr':missed/support}
  item['per_seed'].append({'seed':seed,'threshold':threshold,'source_e1_receipt_sha256':sha256(Path(f'.local/runs/e1-xai-stage1-cicids/cicids-2017/lgbm/seed{seed}.json')),'model_sha256':rec['model_sha256'],'tn':tn,'fp':fp,'fn':fn,'tp':tp,'fpr':fp/int(benign.sum()),'fnr':fn/int(attack.sum()),'recall':tp/int(attack.sum()),'precision':tp/(tp+fp) if tp+fp else 0.0,'roc_auc':float(roc_auc_score(y,score)),'average_precision':float(average_precision_score(y,score)),'inference_seconds':sec,'per_detail':per_detail})
 for metric in ('fpr','fnr','recall','precision','roc_auc','average_precision'):
  vals=[r[metric] for r in item['per_seed']]; item.setdefault('summary',{})[metric]={'mean':statistics.fmean(vals),'sd_sample':statistics.stdev(vals)}
 all_results.append(item)
 print(item['capture_id'],item['support'],item['summary']['fnr'],flush=True)
out={'schema_version':1,'status':'completed_supplementary_external_stage1_transfer','scope':'Source-parity reconstruction of CICIDS-2017 E1 15-feature LightGBM binary models; excluded from E1 denominator. Thresholds taken from original E1 validation receipts; no GeNIS fitting or threshold tuning.','source_dataset':'CICIDS-2017','target_dataset':'GeNIS GECAD v1.0.0','feature_order':list(E1_15_TARGET_FEATURES),'transform_sha256':sha256(Path('.local/runs/cic-seed42/cic-transform.json')),'source_models_reconstructed_from_exact_E1_training_inputs_and_verified_for_threshold_best_iteration_and_all_validation_test_metrics':True,'original_serialized_E1_checkpoints_available':False,'reconstruction_limit':'The original serialized E1 model files were absent. These rebuilt models match each E1 receipt threshold, best iteration, and all validation/test metrics, but are source-parity reconstructions, not bitwise-verified copies of the original checkpoints; repeated multithreaded rebuilds changed serialized hashes for some seeds.','runs':all_results}
outpath=base/'genis-e1-15-transfer.json'; outpath.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print('wrote',outpath,sha256(outpath))
