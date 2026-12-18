# IoT-23 v2 frozen-checkpoint transfer protocol

**Supplementary external transfer; outside the E1 denominator and E6 acceptance
metrics.** This protocol freezes capture selection and the scoring rule before
retrieving the selected capture's `conn.log.labeled`, PCAP, or model predictions.
It is not a preregistered confirmatory study for the original proposal because
IoT-23 v1 captures 8 and 34 and the general v2 catalogue have already been
examined in this project.

## Source and capture selection

Use the official IoT-23 v2 public index and its scenario pages. The publisher
says v2 keeps the original traffic but improves labels and organization, adds
expert labels/configuration, and remains a work in progress. It contains 20
malware and 8 benign captures. See the [v2 index](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/)
and its [capture 21 page](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-21-1/).

Capture selection is deterministic and constrained by the available local
feature extractor and reasonable single-run size:

1. From the official v2 catalogue, retain malware PCAPs no larger than 50 MiB.
2. Exclude captures 8 and 34 because their v1 counterparts were scored here;
   exclude capture 42 because its v2 scenario page was opened during source
   feasibility research before this protocol was written.
3. Sort the remaining capture IDs and choose one with Python's
   `random.Random(20261218).choice`.
4. The eligible set is captures 20 and 21; the selected holdout is
   `CTU-IoT-Malware-Capture-21-1` (Torii).

This selection avoids prior target scoring, but the whole study is still
post-hoc and exploratory. The attack family was known from the catalogue; no
v2 flow labels or target metrics were inspected before lock.

## Frozen scoring procedure

- Load only the saved CICIDS-2017 E1 LightGBM seed 42–46 bundles and their
  source MaxAbs transforms.
- Keep each seed's already-selected CICIDS validation threshold (source FPR
  budget at most 1%). Do not fit or calibrate on IoT-23 v2.
- Extract CICFlowMeter 4.0 flow features from the selected PCAP and map Zeek
  labels using the repository's conservative tuple/interval join. Retain
  `Dst Port` and map the complete registered 15-feature E1 input.
- Verify source bundle/hash/score-array replays before scoring. Use target
  labels only after feature mapping and frozen inference for metrics.
- Report all rows, per-seed confusion counts, FPR/FNR, ROC-AUC/AP when both
  classes are present, label supports, join coverage, and extractor/domain
  shift caveats. No target threshold frontier is used to select a model.

The result is a supplementary single-capture transfer, not a change to the
three-source E1 denominator, a full v2 evaluation, packet-level faithfulness,
Stage 2, live IDS, or SLA evidence.
