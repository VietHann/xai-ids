# Offline transfer check: CICIDS2017 improved → CSE-CIC-IDS2018 improved

This is a **supplementary Stage 1 diagnostic**, not the thesis E1 matrix, a
two-stage result, or evidence of performance in live traffic. Start with the
[pre-scoring protocol and full input audit](cicids-cross-source-protocol.md).
Use only the two **improved** ZIPs from the
[authors’ directory](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/).
Raw CSVs, model files and exact feature vectors do not belong in Git.

**Đã chấm đủ 10 ngày.** Xem [kết quả và JSON tổng hợp](cicids-improved-transfer-full.md).

## Run

Use Python with LightGBM, NumPy, pandas and scikit-learn (see
`requirements-core.txt` for versions); no Torch, GPU or live network input
is required by this runner. Run from repository root, using a new bundle path,
and keep all local artifacts outside version control:

```bash
mkdir -p "$HOME/xai-transfer-run"
RUN="$HOME/xai-transfer-run"
python Framework/cic_improved_transfer.py calibrate \
  --archive /data/CICIDS2017_improved.zip --bundle "$RUN/frozen" \
  > "$RUN/freeze-sha256.txt"
FREEZE="$(cat "$RUN/freeze-sha256.txt")"
python Framework/cic_improved_transfer.py score \
  --bundle "$RUN/frozen" --freeze-sha256 "$FREEZE" \
  --archive /data/CSECICIDS2018_improved.zip --out "$RUN/full.json"
```

The calibration reads the whole SHA-256-pinned 2017 archive. Train on Monday
through Thursday; use Friday for both early stopping and validation threshold
selection. Validation is **not an unbiased performance estimate**. One binary
LightGBM, 1,000-estimator ceiling, balanced weights, patience 50 on binary
log-loss, seed 42, two CPU threads, deterministic column-wise training. No
resampling, scaling, feature selection on test, or threshold retuning. The
seven raw columns are frozen in order. Selection uses the smallest observed
eligible validation score, `>=` for ties, 1% empirical validation FPR budget;
a finite no-alert sentinel is available when no observed score qualifies.

The JSON lock binds the native model, validation cutoff, feature order, code,
source manifest, exact Python/library versions and private source-vector index.
Save the printed lock digest **before** looking at held-out scores. Existing
outputs are not overwritten. Source artifacts should be trusted local inputs.
This digest guards against changes after freezing; it is not a signed attestation.

For bounded memory and per-day checkpoints, pass the exact ZIP member name:

```bash
python Framework/cic_improved_transfer.py score \
  --bundle "$RUN/frozen" --freeze-sha256 "$FREEZE" --archive /data/CSECICIDS2018_improved.zip \
  --day Wednesday-14-02-2018.csv --out "$RUN/day-20180214.json"
# After scoring additional complete members into distinct day-*.json files:
python Framework/cic_improved_transfer.py merge --freeze-sha256 "$FREEZE" \
  --out "$RUN/summary.json" "$RUN"/day-*.json
```

All member names, sizes and CRCs must match the pinned release directory.
Scoring streams each chosen member to EOF and checks its header, labels and
row supports; it aborts on non-finite values, unknown labels, category mismatch,
or integrity errors. No exclusions silently improve performance. Only all ten
distinct verified days yield `coverage=full`; missing days are explicit.
A per-day checkpoint is evidence of a completed *date*, not the entire corpus.
Use fresh paths when extending a summary. Checksums detect corruption, not
independently verified ground truth; report consistency checks are not signatures.

## Interpreting the output

For each day and the micro sum, report integer TN/FP/FN/TP and row-level
FPR, FNR (null if no denominator). Rates are not averaged across days.
The primary test uses Attempted = Normal. Two fixed sensitivity slices
exclude Attempted and exclude test rows whose exact seven-dimensional parsed
float64 vector was seen on any 2017 train **or validation** day. Neither
sensitivity slice replaces the primary population. Duplicated test rows count
as rows, not distinct networks or independent observations. For overlap:
`opposite_2017_label_rows` counts test rows for which at least one matching
source vector has the opposite binary label; `ambiguous_2017_label_rows`
counts those matching both source labels. These are **not** within-test
contradiction counts, attack-deduplication, or proof of attribution. Seven
features can collide for legitimate distinct flows. Timing excludes network
download and is not a detection-latency SLA.
