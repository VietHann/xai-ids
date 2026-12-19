# CTU-IDSEVAL-6 post-hoc XAI protocol

**Status:** locked before computing explanations. This is a supplementary,
exploratory analysis of the already scored CTU-IDSEVAL-6 v1 joined rows. It is
outside E1/E6 acceptance denominators and does not change the primary
SIMARGL2021 `LABEL` denominator.

## Scope and fixed inputs

Explain every binary-scored row in the hash-bound
`mapped-joined-amendment2.csv` with each of the five saved CICIDS-2017 E1
Stage 1 LightGBM models (seeds 42–46). The join contains 15,238 rows; the
2,212 publisher `Background` rows are excluded exactly as in the frozen
transfer scoring receipt, leaving 13,026 Normal/Attack rows for explanation.
Use the source-only MaxAbs transform,
feature order, model artifacts, and source validation thresholds already
bound by the CTU Stage 1 transfer receipt. No fitting, threshold selection,
feature selection, row filtering, or resampling is performed for this
analysis. The input score and score-blind preflight receipts, mapped CSV, source
transform, and all five source model identities must verify before explanation.

Compute TreeSHAP in raw-margin (`raw`) space for all rows, in bounded batches.
For every batch, verify that expected value plus feature contributions
reconstructs the frozen model's raw margin to absolute tolerance `1e-8`.
Also verify transformed-row probabilities are finite. Summaries group
explanations by capture, publisher binary label, and the frozen threshold
outcome (`false_negative`, `true_positive`, `false_positive`, `true_negative`).
Report support, mean absolute contribution, mean signed contribution, and
top-five absolute-contribution frequency for each available cohort, per seed.

## Interpretation limits

These are model explanations on a cross-dataset, cross-extractor subset aligned
to publisher labels. The label source is not independently adjudicated; only
8.33% of extracted CFM rows joined in the preceding diagnostic; source
extractor provenance is unbound; and some capture/cohort supports are small.
TreeSHAP additivity checks verify decomposition of the model output, not
faithfulness to the network event, causal feature effects, correctness of
publisher labels, analyst utility, or operational alert quality. Results are
post-hoc and descriptive, not confirmatory and not an acceptance result.

## Reproduction

Run `scripts/explain_ctu_idseval6_posthoc.py` with the pinned packet image. The
runner writes aggregate JSON and Markdown to `/work/ctu-idseval6-posthoc-xai/`;
row-level features and explanations are never written by the runner.
