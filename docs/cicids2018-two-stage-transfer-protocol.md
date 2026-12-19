# Post-hoc two-stage CICIDS2017 → CICIDS2018 transfer

## Scope

This supplemental run evaluates the existing five-seed CICIDS2017 E1/E2
pipeline on the complete, author-published `CSECICIDS2018_improved.zip` flow
archive. The target archive was examined previously for the binary seven-feature
transfer, so this is explicitly **post-hoc exploratory transfer**, not a new
confirmatory test, a change to E1/E2 denominators, or evidence of deployment
performance. The primary E1 denominator and the SIMARGL2021 public v1 `LABEL`
decision remain unchanged.

The dataset publisher describes the collection as per-day traffic with labels
and CICFlowMeter-V3 features, and publishes both raw PCAP/logs and processed
flow CSVs. This procedure uses the already pinned processed archive and does
not claim independent label adjudication. See the [official dataset page](https://www.unb.ca/cic/datasets/ids-2018.html)
and the [authors' improved archive directory](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/).

## Frozen evaluation

- Source: CICIDS2017 primary E1 LightGBM and matched E2 `TabNet + k-Means
  SMOTE`, seeds 42–46. Load only artifacts whose `bundle.json`, experiment
  manifest, `complete.json`, and every artifact SHA-256 verify.
- E2 seed 42 and seeds 43–46 carry different historical launcher/identity
  hashes. Their exact source hashes resolve to Git commits
  `b06994b0f842c01b84e6527c46e807d39353c933` (seed 42) and
  `9509ade4f70dc232106faef7386d80f1871054c7` (seeds 43–46). The diff is the
  recovery/locking launcher, SIMARGL2022 identity support, and an optional
  explicit raw split; the Stage 2
  trainer, TabNet implementation, thresholds, source dataset, feature order,
  and model recipe hashes are identical. The later raw-split option is unused
  for this CICIDS2017 row-split run. The scorer preserves each seed's recorded
  source code hashes in its freeze receipt.
- Target: all ten members in `Framework/cic_improved_manifest.json`, in full;
  verify the exact member set, byte sizes, compression sizes, CRC-32, row
  support, labels, and complete EOF for every member. No day or row is sampled
  or omitted.
- Stage 1 input mapping is frozen in target-column order:
  `Packet Length Std`, `Total Length of Bwd Packet`, `Subflow Bwd Bytes`,
  `Dst Port`, `Packet Length Variance`, `Bwd Packet Length Mean`,
  `Bwd Segment Size Avg`, `Bwd Packet Length Max`, `Bwd Init Win Bytes`,
  `Total Length of Fwd Packet`, `Subflow Fwd Bytes`, `FWD Init Win Bytes`,
  `Average Packet Size`, `Packet Length Mean`, and `Packet Length Max`.
  These map positionally to the 15 CICIDS2017 primary E1 features; apply the
  source `maxabs_float32` scale without refitting it.
- Binary labels: `BENIGN` is Normal; every other publisher label, including
  `Attempted`, is Attack, matching the primary source preprocessor's treatment.
- Stage 2 maps DoS/DDoS labels to `DoS/DDoS`; FTP/SSH brute-force labels to
  `Brute Force`; web-attack labels to `Web Attack`; botnet labels to `Bot`;
  and infiltration labels to `Infiltration`. In particular,
  `Infiltration - NMAP Portscan` follows the publisher's parent
  `Infiltration` category. CICIDS2018 supplies no standalone `PortScan` target
  label; report its zero support and do not invent one.
- Use the E1 validation threshold for the matching seed, unchanged. Do not
  calibrate, tune, select features, or refit on target rows. Run Stage 2 on all
  Stage 1 alerts, including false positives.
- Report binary Stage 1 confusion/rates/AUC, Stage 2 family metrics among
  gate-detected target attacks, and full-stack seven-class confusion and
  per-class metrics. Rates are calculated per seed and for aggregate counts;
  target rows are correlated within capture day.

## Freeze and scoring

After downloading the public archive, freeze a receipt that binds the archive
SHA-256, target member manifest, label/feature mapping, code hash, runtime,
source model hashes, and validation thresholds. Save this receipt before
scoring. The runner refuses a changed archive, model, threshold, mapping, or
source identity and refuses to overwrite a completed output. It streams the
target ZIP; raw PCAPs, target flow rows, predictions, and score arrays remain
outside Git. Only the aggregate JSON and report are publishable.

The prior binary seven-feature CICIDS2017-improved → CICIDS2018-improved
diagnostic used a separately retrained seven-feature model and treated
`Attempted` rows as Normal. Its numbers are not pooled with this primary-E1
15-feature two-stage transfer; the label policy differs by design.

## Interpretation limits

The 2018 archive is a separate collection and offers day-level grouping, but
this new analysis is post-hoc because the same archive was already examined.
Both releases use the CICFlowMeter family, while exact extraction parity and
independent flow-label adjudication are unavailable. The publisher taxonomy
has no standalone PortScan class. This analysis can characterize external
two-stage transfer and expose failure modes; it cannot establish a prospective
capture holdout, structural XAI faithfulness, SOC utility, or a live IDS SLA.
