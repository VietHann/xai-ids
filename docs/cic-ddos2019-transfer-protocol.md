# CIC-DDoS2019 frozen Stage 1 transfer protocol

**Protocol freeze: 2026-12-21 08:33 UTC, before downloading or reading target rows.**
The access/preflight check established only public metadata, file size, licence,
and file SHA-256. It did not read target rows or labels and did not load a model.

## Question and evidence class

This is a post-hoc exploratory flow-file transfer from the frozen CICIDS-2017
Stage 1 models to the separate CIC-DDoS2019 publisher CSV. It is not part of
the 105-run E1 denominator and cannot establish capture/session-independent
holdout validity: the public Mendeley release is one aggregate CSV and its
metadata does not expose capture-keyed PCAP provenance. Do not call it a PCAP
reproduction, capture holdout, or operational evaluation.

## Target identity and access gate

- Publisher record: [Mendeley Data, CIC-DDoS2019 Dataset, V1](https://data.mendeley.com/datasets/ssnc74xm6r/1), DOI `10.17632/ssnc74xm6r.1`, CC BY 4.0.
- Expected target file: `cicddos2019_dataset.csv`, 154,662,153 bytes, SHA-256 `97af3b16e45f5309a6492cc16d947a74fdc135267f03756b8cea2eb13f4b2379` (public file metadata, checked before download).
- Official CIC description says the dataset includes benign and DDoS traffic, flow CSVs labeled using time and network tuple, and flows extracted with CICFlowMeter-V3; record those as publisher claims, not independently verified provenance ([UNB dataset page](https://www.unb.ca/cic/datasets/ddos-2019.html)).
- Stop before model loading if the downloaded bytes do not match the pinned size/hash, the CSV has duplicate/missing headers, any of the 15 frozen source feature names is absent, labels are absent/blank, numeric features are non-finite, or both binary classes are not present. Additional target columns are ignored; do not alias/rename columns, repair, impute, or sample target rows. Report failed preflight only.

## Frozen source models and transform

- Use only CICIDS-2017 E1 Stage 1 LightGBM seeds 42–46 from the existing
  `.local/runs/cic-seed42` through `cic-seed46` bundles. Bundle manifest SHA-256s:
  - seed 42 `3ca92e4f188b67358e71a6b0b41dfcb7ee614752328b7fbf6f4ed3745c3ed245`
  - seed 43 `0350244cbf9abee96b7cc0f5ba8c1aae7bbefb5da72074afa1334b1429573f40`
  - seed 44 `cbfed2a28b9f3b4f9ecdf52dc59c946e973a300ae8583617217ffddceda03ec6`
  - seed 45 `174a1c11d9a11d3d72344c77ac70c9308c2d6facd278f5825550b8ccc33d0c11`
  - seed 46 `89ba54bd94a8804714c8e2675707d28e1b1f18c5f7d5510ec6163706fc37af50`
- Require the exact 15 CICIDS E1 top-feature column names and preserve their
  E1 order. Reuse each source bundle's fitted MaxAbs transform and frozen
  threshold. No target scaling, fitting, feature selection, row deduplication,
  resampling, threshold adjustment, or model selection is allowed.
- Keep the five source thresholds and model identities paired as recorded in
  the E1 receipt. Report seed-level results and mean ± sample SD; these five
  models share the same target file and are not independent target samples.

## Label and metric rules

- Preserve the publisher's original label values in the audit summary.
- Binary Stage 1 mapping is fixed before scoring: `BENIGN` → Normal; every
  other nonempty publisher label → Attack. Do not infer or rewrite attack
  families for the binary score.
- Score every valid target row once with each frozen seed; no label-based
  sampling. Report per-seed confusion counts, FPR, FNR, recall, F1, ROC-AUC,
  and runtime, plus per-original-label support and attack miss rate. Include
  the aggregate row count, publisher label counts, and any unsupported/missing
  values. Do not report a pooled ROC-AUC in place of the per-seed results.
- Report inference cost separately from file I/O. No Stage 2 or XAI claim is
  made by this Stage 1 transfer protocol.

## Interpretation boundary

Any score is exploratory evidence on an aggregate publisher CSV. It may show
negative transfer or compatibility with the frozen 15-feature transform, but
it does not validate exact CICFlowMeter-V3 extraction, flow-label joins,
capture independence, analyst utility, structural explanation faithfulness,
or live SLA. Keep SIMARGL2021 public v1 `LABEL` as the primary E1 denominator;
this result, if the access gate passes, is reported separately.
