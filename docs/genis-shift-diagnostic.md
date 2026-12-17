# GeNIS multi-capture shift and score explanation audit

**Run date:** 17 December 2026. This is a post-score diagnostic for the six
exploratory CICIDS-to-GeNIS transfer runs in
[the transfer report](genis-multicapture-transfer.md). It asks whether the
large false-negative rates align with feature-distribution differences and
whether the frozen models use a consistent set of features on missed attacks.
It does not select a new model or threshold.

## Frozen source and method

The reference is the 555,550 CICIDS-2017 seed-42 **training rows only** from the
verified local bundle (`bundle.json` SHA-256
`3ca92e4f188b67358e71a6b0b41dfcb7ee614752328b7fbf6f4ed3745c3ed245`). The
selected seven feature columns and train-only max-absolute transform match the
frozen source transfer receipt and saved model hashes. Source labels are
reconstructed from the bundled class IDs (`BENIGN` versus all attack classes).
The source test set is not read. Each target capture is checked against its
mapped CSV, strict tuple/window join receipt, transfer receipt, and the five
source model hashes. Full-row scores and confusion counts are replayed against
the original receipts before SHAP is computed.

PSI uses ten CICIDS train decile bins and half-count smoothing. It is reported
for attack-to-attack and benign-to-benign comparisons, plus each target attack
detail label. TreeSHAP is computed in raw-margin space on a deterministic
without-replacement sample capped at 2,000 rows per outcome (`TP`, `FN`, `FP`,
`TN`) and seed; the published transfer metrics still use all mapped rows.

## Results

The largest attack-conditional PSI feature is the same across the six capture
runs. The table includes detail-label support and source-threshold FNR from
the corresponding five-seed transfer receipts.

| GeNIS attack detail | Support | FNR mean ± SD | Largest attack PSI feature | PSI |
|---|---:|---:|---|---:|
| DoS Hulk | 47,728 | 84.116% ± 0.312% | Total Length of Bwd Packet | 12.946 |
| Brute Force SMB | 10,000 | 100.000% ± 0.000% | Total Length of Bwd Packet | 11.498 |
| Brute Force SSH (separate capture) | 3,989 | 94.179% ± 0.011% | Total Length of Bwd Packet | 10.647 |
| Brute Force FTP | 6,009 | 20.479% ± 26.886% | Total Length of Bwd Packet | 11.027 |
| Brute Force SSH (SSH/FTP capture) | 4,092 | 89.233% ± 0.033% | Total Length of Bwd Packet | 10.671 |
| DoS Slowloris | 29,095 | 94.128% ± 0.127% | Total Length of Bwd Packet | 12.487 |
| DoS UDP | 65,536 | 100.000% ± 0.000% | Total Length of Bwd Packet | 13.239 |

`Total Length of Bwd Packet` is the CICFlowMeter 4.0 target column mapped from
CICIDS' `Total Length of Bwd Packets`. The next largest attack PSI values are
`Bwd Packet Length Mean` (9.438–12.024) and `Packet Length Max` (8.972–11.510)
across attack details. For the reused benign capture, the largest conditional
PSI is `Packet Length Mean` at 4.114; this is one benign sample reused in each
run, not six independent replications.

TreeSHAP's largest mean-absolute attribution among missed attacks was not
stable across seeds: the most frequent top feature varied by capture (for
example, `Total Length of Bwd Packets` led four of five Slowloris seeds while
`Total Length of Fwd Packets` led four of five UDP seeds). Missed-attack signed
contributions also vary: some top features push scores toward Attack and others
push toward Benign. This does not support a single feature-level cause for the
negative transfer. Maximum absolute additivity error was below `6.3e-14` for
every seed/capture run.

Full per-feature PSI, quantiles, label/detail support, replay parity, per-seed
outcome support, sampled TreeSHAP summaries, and input hashes are in the
[machine-readable receipt](results/genis-shift-diagnostic-20261217.json). The
analysis can be rerun with `Framework/genis_shift_diagnostic.py` from the repo
root. Use a new output path because the runner refuses to overwrite receipts.

```sh
docker run --rm -v "$PWD:/work" -w /work xai-ids:benchmark \
  python Framework/genis_shift_diagnostic.py \
  --source-bundle .local/runs/cic-seed42 \
  --source-transfer-receipt .local/runs/iot23-cfm-join-v2-20261217/ctu8-transfer.json \
  --source-model-dir .local/runs/iot23-cfm-join-v2-20261217/ctu8-models \
  --capture .local/runs/genis-preflight/geNIS-mapped.csv \
    .local/runs/genis-preflight/geNIS-join.json \
    .local/runs/genis-preflight/geNIS-transfer.json \
  --capture .local/runs/genis-multicapture-20261217/mapped/bruteforce-smb.csv \
    .local/runs/genis-multicapture-20261217/mapped/bruteforce-smb.json \
    docs/results/genis-cicids-transfer-bruteforce-smb-20261217.json \
  --capture .local/runs/genis-multicapture-20261217/mapped/bruteforce-ssh.csv \
    .local/runs/genis-multicapture-20261217/mapped/bruteforce-ssh.json \
    docs/results/genis-cicids-transfer-bruteforce-ssh-20261217.json \
  --capture .local/runs/genis-multicapture-20261217/mapped/bruteforce-ssh-ftp.csv \
    .local/runs/genis-multicapture-20261217/mapped/bruteforce-ssh-ftp.json \
    docs/results/genis-cicids-transfer-bruteforce-ssh-ftp-20261217.json \
  --capture .local/runs/genis-multicapture-20261217/mapped/dos-slowloris.csv \
    .local/runs/genis-multicapture-20261217/mapped/dos-slowloris.json \
    docs/results/genis-cicids-transfer-dos-slowloris-20261217.json \
  --capture .local/runs/genis-multicapture-20261217/mapped/dos-udp.csv \
    .local/runs/genis-multicapture-20261217/mapped/dos-udp.json \
    docs/results/genis-cicids-transfer-dos-udp-20261217.json \
  --output-json .local/runs/genis-multicapture-20261217/genis-shift-diagnostic-rerun.json
```

## Limits

- The attack captures were selected after preflight, so this is exploratory and
  not a confirmatory holdout.
- CICFlowMeter 4.0 differs from the CICIDS publisher extractor. PSI includes
  capture differences and extractor differences; it cannot separate them.
- PSI is marginal and descriptive. It is not an inferential test or causal
  explanation. TreeSHAP describes the frozen model's score, not the cause of
  its miss or the correctness of an explanation.
- The five transfer runs reuse the same benign-background capture. Do not pool
  repeated benign rows as independent samples.
- This is a seven-feature supplementary Stage 1 transfer. It does not validate
  the primary 15-feature E1 checkpoint, Stage 2, E6 faithfulness, the SIMARGL
  sensor, or production operation.
