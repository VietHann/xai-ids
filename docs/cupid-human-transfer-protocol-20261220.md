# Frozen protocol: CICIDS-2017 → CUPID human-generated flows

**Status:** protocol frozen before retrieving CUPID target rows or scoring.
This is a supplemental external-transfer diagnostic, outside E1/E6 and outside
the SIMARGL2021 public `LABEL` denominator.

## Source and scope

- Official source: `CUPID-Human-Labeled.csv` from the [CUPID project
  page](https://www.cupid.directory/). The project page states CC BY-SA 4.0
  and links the paper/processing notebook.
- The paper describes a separate emulated enterprise testbed with human
  penetration testers, benign user traffic, PCAP capture and CICFlowMeter flow
  extraction. The publisher notebook labels human DVWA traffic as Attack when
  `Src IP` is `10.10.10.1` or `10.10.10.2`; its benign surfing rows are labelled
  Normal. Preserve the publisher label as released; do not invent a new label.
- Target protocol is binary Stage 1 only. No Stage 2 retraining, calibration,
  feature fitting, threshold selection or XAI claim is permitted on CUPID.
- Use the five frozen CICIDS-2017 E1 LightGBM bundles/seeds 42–46 and their
  recorded validation thresholds. Report each seed separately and aggregate
  mean ± SD only after all five have been scored.

## Preflight gates (before model load)

1. Download only the official human-labelled CSV to `.local/data/cupid/`;
   record URL, exact byte count and SHA-256. Do not put the dataset in Git or
   the source/replay ZIP.
2. Check exact header, duplicate/missing columns, row widths, numeric parsing,
   finite values and publisher-label vocabulary. Do not inspect model scores.
3. Map the 15 frozen CICIDS input features by exact publisher header and
   compare units/definitions with the source CICFlowMeter recipe. Exclude
   Flow ID, addresses, ports not present in the frozen bundle, timestamp,
   label and all metadata from model input. If any required feature is missing,
   duplicated or has unverified semantics, stop without loading the model.
4. Record class support and label-source evidence from the publisher rule.
   If either class is absent, or the CSV cannot be tied to the described human
   collection, stop. Never infer an independent capture/session partition from
   timestamps alone.

## Scoring and reporting

If every preflight gate passes, apply the frozen Stage 1 preprocessing and
score the full eligible CSV once. Do not rebalance, refit or choose a threshold
on CUPID. Report source-row support, excluded-row counts/reasons, coverage,
TP/FP/TN/FN, FPR, FNR, recall, F1, ROC-AUC and average precision per seed.
Keep publisher captures/label limitations and extractor-version uncertainty
visible; do not claim capture-level independence for each CSV row. The result
can be called an external-dataset transfer diagnostic only. It cannot certify
operational performance or replace an adjudicated holdout.

## Provenance notes

The official project page links a human CICFlowMeter archive whose current
HEAD returned HTTP 404 during a metadata-only check; the labelled human CSV
was listed separately and its HEAD response reported 142,357,216 bytes. This
protocol therefore targets the labelled CSV only and will record its content
hash after download. Public documentation says CICFlowMeter was used but does
not establish an exact tool version for this CSV. Even if all gates pass, that
version uncertainty limits the claim to exploratory transfer.

Sources: [CUPID project page and package list](https://www.cupid.directory/),
[CUPID paper](https://doi.org/10.1016/j.sysarc.2022.102621), and
[publisher processing notebook](https://cupid.directory/CUPID-Data-Processing.html).

## Pre-score amendment: label/source-IP gate

The first implementation of the preflight interpreted the notebook's two
attacker source IPs as a global equivalence for `Label == Attack`. Its first
score-blind scan stopped because 16,104 rows labelled Normal also used those
source IPs. No model was loaded and no prediction was produced during that
scan. Reading the publisher notebook clarified that benign surfing captures
are labelled Normal separately, then concatenated with DVWA attack captures;
therefore a tester IP can legitimately appear in both classes.

The gate is corrected before scoring: require binary label support, finite
values in all 15 frozen features, and require every Attack-labelled row to
have one of the publisher-listed attacker IPs. Preserve all publisher labels,
including Normal rows from those IPs. This amendment does not change model,
feature map, transform, threshold, or metrics. The initial stop and corrected
aggregate scan are documented in the preflight receipt. Since target labels
were inspected to resolve the gate, all ensuing metrics remain explicitly
exploratory and cannot be presented as a confirmatory blind holdout.
