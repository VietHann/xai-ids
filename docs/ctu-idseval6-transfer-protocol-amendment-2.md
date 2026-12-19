# CTU-IDSEVAL-6 transfer protocol amendment 2

**Status: amended after score-blind join diagnostics and extractor-source audit,
before any target model score was computed.** Bind this amendment with the
original protocol and amendment 1 in the preflight and score receipts.

## Evidence motivating the clarification

1. CICFlowMeter 4.0 `BasicFlow` formats target start timestamps with
   `dd/MM/yyyy hh:mm:ss`, truncating the sub-second component. A 0.51-second
   join window can therefore reject a true tuple/interval match by up to just
   under one second. Use a symmetric **1.001-second** maximum tolerance, which
   covers the documented one-second quantization plus 1 ms. Ambiguous matches
   remain subject to the label-consistency rule below and the reuse filter.
2. The first strict one-to-one pass, at 0.51 seconds, found 709 Normal and
   6,856 Attack joined CFM rows. It also found **11,715** CFM rows overlapping
   multiple Zeek rows, with **zero** binary or detailed-label conflicts among
   those candidates. CICFlowMeter's 120-second flow timeout/5-second activity
   timeout and Zeek's publisher flow boundaries can partition one tuple
   differently.
3. The 15-feature source receipt does not pin its original CICFlowMeter binary.
   Source and target therefore remain cross-extractor. `Average Packet Size`
   and `Packet Length Mean` are separate source features: the CICIDS-2017
   source CSVs contain many valid rows where they differ, and CICFlowMeter 4.0
   computes them through separate code paths/denominators. Do not assert they
   are equal or substitute one for the other. Keep the target's matching
   named CICFlowMeter 4.0 columns. Continue to verify only formula invariants
   that hold within this pinned target build.

## Locked clarification

- A CFM row may map to more than one Zeek row only when the bidirectional
  5-tuple and quantized intervals match and **all candidate Zeek rows have
  exactly the same high-level and detailed publisher labels**. Map the CFM
  row once with that shared label; never duplicate its feature vector.
- If binary or detailed labels differ, drop that CFM row and record a label
  conflict. If a Zeek row would be reused by multiple CFM rows, drop every
  affected CFM row. Report all ambiguous, conflicting, reused, unmatched and
  excluded support counts per capture.
- Use interval tolerance **1.001 seconds**, not 0.51 seconds, for the reason
  above. Keep all six captures and every row passing this rule; do not select
  based on model output.
- The target is eligible for scoring only if the hash-bound source models and
  transform verify, the feature schema and valid target invariants pass, no
  conflicting label mappings remain among included rows, and at least 20
  joined Normal and 20 joined Attack rows remain. Report extraction/join
  coverage prominently; the joined subset is not the whole publisher flow
  population.

This is an explicit pre-score amendment based on data/extractor mechanics and
score-blind support diagnostics. It is not a preregistered benchmark and does
not change the E1 denominator. No target model scores were computed before
this amendment.
