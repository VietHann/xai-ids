"""Train missing E3 models with immutable prepared inputs; existing Stage 2 weights are reused."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib,json
from pathlib import Path
import subprocess,sys

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nsl-kdd",type=Path,required=True)
    p.add_argument("--cicids-2017",type=Path,required=True)
    p.add_argument("--e2-root",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--workers",type=int,default=3)
    args=p.parse_args()
    if args.workers<1:
        p.error("Workers must be positive")
    code=Path(__file__).resolve().parent
    out=args.out.resolve()
    e2_manifest=args.e2_root/"manifest.json"
    seeds=(42,43,44,45,46)
    sources={"nsl-kdd":(args.nsl_kdd.resolve(),13,6),"cicids-2017":(args.cicids_2017.resolve(),3,2)}
    jobs=[]
    e2=json.loads(e2_manifest.read_text())
    def hash_file(p):
     with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
    meta={"datasets":{},"mode":"raw-row-split (CICIDS), official test (NSL)","policy":"single TabNet no resampling, update-cap-matched approximation; LightGBM native","code_sha256":{f:hash_file(code/f) for f in ('two_stage.py','stage2.py','All_models.py','tabnet_model.py','threshold_audit.py')}}
    for ds,(d,epoch,pa) in sources.items():
     hashes={f:hash_file(d/f) for f in e2['datasets'][ds]['data_sha256']}
     assert hashes==e2['datasets'][ds]['data_sha256']
     meta['datasets'][ds]={'data_sha256':hashes,'seeds':list(seeds),'single_tabnet_max_epochs':epoch,'single_tabnet_patience':pa}
     for seed in seeds:
      for kind in ('stage1','lgbm','tabnet'):
       folder=out/ds/kind/f'seed{seed}'
       if kind=='stage1':
        argv=[str(code/'two_stage.py'),'stage1','--data-dir',str(d),'--out',str(folder),'--seed',str(seed),'--max-fpr','0.01']
        artifacts=('threshold.json','score_manifest.json','p_attack_val.npy','p_attack_test.npy')
        run=folder
       else:
        argv=[str(code/'stage2.py'),'--data-dir',str(d),'--model',kind,'--resample','none',
              '--output-dir',str(folder),'--seeds',str(seed),'--all-classes','--save-all-proba','--quiet']
        if kind=='tabnet':
         argv+=['--max-epochs',str(epoch),'--patience',str(pa)]
        artifacts=('label_map.json','proba_val_all.npy','proba_test_all.npy','metrics.json')
        run=folder/'runs'/f'{kind}_none_all'/f'seed{seed}'
       jobs.append((ds,kind,seed,folder,run,artifacts,argv))
    out.mkdir(parents=True,exist_ok=True)
    fp=out/'manifest.json'
    if fp.exists() and json.loads(fp.read_text())!=meta:
     raise ValueError('E3 configuration or split changed; refusing to reuse runs')
    fp.write_text(json.dumps(meta,indent=2)+'\n')
    def launch(x):
     ds,kind,seed,folder,run,artifacts,argv=x
     folder.mkdir(parents=True,exist_ok=True)
     marker=folder/'done.json'
     if not marker.exists():
      with (folder/'run.log').open('w') as log:
       subprocess.run([sys.executable,*argv],stdout=log,stderr=subprocess.STDOUT,check=True)
      payload={f:hash_file(run/f) for f in artifacts}
      tmp=folder/'done.tmp'
      tmp.write_text(json.dumps(payload,indent=2)+'\n')
      tmp.replace(marker)
     print(ds,kind,seed,'ready',flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
     list(ex.map(launch,jobs))


if __name__=="__main__":
    main()
