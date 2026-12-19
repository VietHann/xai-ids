# MedBIoT Mirai transfer protocol amendment

**Frozen after score-blind extraction and before loading source models or
target scores.** This amendment clarifies CICFlowMeter 4.0 output counting only;
it does not change the PCAPs, feature set, eligibility support, labels, source
models, or thresholds.

For the pinned CICFlowMeter 4.0 runtime, the terminal `is done. total N flows`
counter includes the CSV header. The raw CSV therefore contains `N - 1` data
rows. The preflight must verify this exact relation for each capture and retain
both counts. The original protocol required both raw counts to be recorded but
did not define their relationship. The first extraction showed a one-row
difference in both files; the raw outputs and logs were checked without loading
or scoring a model. Any other difference fails the gate.

All other protocol conditions remain unchanged. A failed relation stops the
run before model scoring.
