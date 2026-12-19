# CTU-IDSEVAL-6 transfer protocol amendment 1

**Status: amended before any target model score was computed.** The original
protocol remains at [ctu-idseval6-transfer-protocol.md](ctu-idseval6-transfer-protocol.md)
and is preserved unchanged. This amendment is bound alongside it in all
preflight and score receipts.

## Reason and evidence

The repo contains the five frozen CICIDS-2017 E1 model bundles, the 15-column
feature order, and the source MaxAbs transform, but does not bind the exact
CICFlowMeter executable/build that produced the original CICIDS-2017 CSVs.
CTU-IDSEVAL-6 target PCAPs are now being extracted with the hash-recorded
CICFlowMeter 4.0 JAR/native library. Exact source-to-target extractor parity
therefore cannot be asserted from available evidence.

## Locked clarification

- Keep the complete six-capture target, original binary label mapping,
  publisher Zeek join, five CICIDS E1 source models, source transform, and
  source thresholds unchanged.
- Treat the result as a **cross-dataset, cross-extractor Stage 1 transfer
  diagnostic**. Do not attribute any observed difference solely to capture
  generalization or claim exact feature-extractor parity.
- The target measurement version is CICFlowMeter 4.0; the source version is
  **unknown/unbound**. Preserve the exact 15 source feature names and order.
  Verify their available units and formula invariants on target CFM output;
  if any feature has incompatible meaning or target support cannot be joined
  without ambiguity, stop before scoring and report that gate failure.
- Do not tune, refit, recalibrate, select captures, remove valid target rows,
  or change the background-label policy based on preflight or score results.
- No target model scores were produced before this amendment. The only target
  artifacts inspected so far are archive metadata/member hashes, README and
  summary, CFM schemas/rows, Zeek schemas/labels, and source-compatible
  extraction/join support. The stage-1 source models were independently
  replay-verified against their E1 receipts without using target rows.

The amendment does not expand the E1 denominator and does not make this a
confirmatory test, an independently adjudicated human-label study, an XAI
faithfulness test, or a production evaluation.
