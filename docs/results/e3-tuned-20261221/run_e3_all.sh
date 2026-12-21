#!/bin/bash
set -u
cd /Users/viethann/xai-ids
OUT=/work/e3-tuned-20261221/audits
for seed in 42 43 44 45 46; do
 for ds in nsl-kdd cicids-2017; do
  if [ "$ds" = nsl-kdd ]; then DATA=/work/nsl-seed42/prepared; else DATA=/work/cic-seed42/prepared; fi
  for kind in two-tabnet two-lgbm single; do
   name="${ds}_${kind}_seed${seed}"
   if [ -f ".local/runs/e3-tuned-20261221/audits/${name}.json" ]; then continue; fi
   XAI_IMAGE=xai-ids:packet scripts/local.sh run python Framework/e3_matched_fpr.py --data-dir $DATA --e2-root /work/e2-tuned-20261221 --run-root /work/e3-tuned-20261221 --dataset $ds --kind $kind --seed $seed --out $OUT/${name}.json > .local/runs/e3-tuned-20261221/audits/${name}.log 2>&1
   echo "$name rc=$?"
  done
 done
done
echo ALL_DONE
