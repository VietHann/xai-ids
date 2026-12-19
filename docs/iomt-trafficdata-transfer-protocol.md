# IoMT-TrafficData external Stage 1 transfer protocol

Protocol frozen 2026-12-19, before target PCAP extraction, label joins, or model
scoring. This is a supplemental external transfer outside the primary E1
denominator and does not alter the SIMARGL2021 `LABEL` acceptance source.

## Target source and scope

- Dataset: [IoMT-TrafficData v1.0.0](https://zenodo.org/records/8116338),
  published by Areia et al.; Zenodo metadata identifies CC BY 4.0 and one
  archive `ML-Based IDS IoMT.zip` (2,703,517,380 bytes; publisher MD5
  `f074d72ee924c3307d188deb7c663661`).
- Use all IP-based packet captures present in the archive: the single `Normal`
  capture and every file under `IP-Based/Malicious` (Apache Killer, Net Scan,
  RUDY, Slow Loris, Slow Read, two ARP Spoofing captures, CAM Table Overflow,
  and MQTT Malaria). Do not select captures after inspecting model scores.
- Do not use BLE captures or the publisher’s extracted flow features as model
  inputs. Re-extract target traffic with the locally pinned CICFlowMeter 4.0
  executable so the frozen CICIDS E1 feature definitions/order can be checked.
- Publisher labels are scenario/capture-derived. Never assign all flows in an
  attack PCAP a per-flow ground-truth label by assumption. If an exact, unique,
  finite row-level join to the publisher IP-flow table is possible, use only
  rows whose source label agrees with the capture scenario and whose source
  row is not reused; report dropped and ambiguous rows by capture. If no such
  join is possible, report only per-capture alert fractions and score
  distributions. In that case do not report target FPR/FNR/recall or pooled
  flow-level classification metrics.

## Frozen source and analysis

- Source models: CICIDS2017 Stage 1 LightGBM seeds 42–46, verified against
  their E1 receipts, bundles, score manifests, saved validation/test scores,
  thresholds, and best iterations.
- Input order: exact E1 15-feature CICFlowMeter order from
  `Framework/genis_cfm_join.py`; map only documented CICFlowMeter 4.0 column
  aliases. Reject missing, duplicate, nonfinite, or semantically unsupported
  columns/rows. Apply the saved CICIDS max-absolute scales unchanged.
- Use each seed’s existing E1 validation-selected threshold under the 1% FPR
  budget. No target-data fit, resampling, feature selection, calibration,
  threshold change, or tuning.
- Score the full predeclared set of extracted rows once. Report per-capture
  support, alert count/fraction, and score distributions. If unique row-level
  labels are joined, additionally report those metrics on the mapped subset;
  captures, not flow rows, are the independent target units. Report mean and
  sample SD across the five source-model seeds; do not imply that model seeds
  are target-population replicates.

## Stop gates and interpretation

Before scoring, verify archive source/version/hash, every extracted PCAP CRC and
SHA-256, capture inventory, extractor version, label-join audit status, all 15
feature semantics/order, and source bundle hashes. If any gate fails, preserve
a preflight-only report and do not emit model scores. If the row-level join
gate fails, retain the capture-level-only scope above.

Even if scoring is admissible, this is exploratory transfer evidence: publisher
labels are not independent human adjudication; a capture-level attack scenario
can include background/benign flows; one benign capture limits false-alarm
generalization; and CICFlowMeter remains a different feature extraction pass
from the source dataset. It cannot satisfy confirmatory holdout, E6 structural
faithfulness, SOC review, live IDS, or SLA acceptance.
