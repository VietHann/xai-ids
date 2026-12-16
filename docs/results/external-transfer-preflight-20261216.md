# TRUST Lab external-transfer preflight and disposition

**Updated:** 16/12/2026. The initial preflight excluded TRUST Lab because the
canonical `PortScan.csv.gz` at the pinned author commit is truncated. A
subsequent check found the author's `PortScan_recovered.csv.zip` at that same
commit. Its Git blob hash matches, ZIP CRC passes, and its recovered member
contains 107,566 complete rows. The full 16-session collection therefore
passed input preflight using that recovered member; the truncated gzip was not
used. The completed transfer score is in
[the result report](../trustlab-transfer-full.md) and
[the aggregate JSON](trustlab-transfer-20261216.json).

## Pinned source and audit

The source is `trustlabupct/trustlab_dataset` at commit
`c207488ba85804d74ff82413122e9762b7a4c529`. The author paper reports 16
single-class capture files, about 4.6 million bidirectional flows and
CICFlowMeter 4.0 extraction, with capture/session boundaries relevant to
splitting ([article, methods](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1803271/full)).
The institution lists dataset DOI 10.82432/10317/21203 and CC BY 4.0
([metadata](https://portalinvestigacion.upct.es/documentos/69821f20df011a1efbe63b28?lang=en_US)).

The full audit verified Git blob SHA-1 and SHA-256 for every used archive
member, decompression/ZIP integrity, row widths, label values, all seven
registered transfer features, finiteness and row counts. It found 4,501,678
rows across the 16 files: 2,572,388 Benign and 1,929,290 Attack. The seven
mapped feature headers are consistent and finite. Some unused columns vary in
spelling or presence, so this does not establish full-schema equivalence.
Per-file hashes and supports are recorded in
[the input manifest](trustlab-dataset-preflight-20261216.json).

## Scoring disposition

A pre-score protocol locked the CICIDS2017 improved source training and
validation policy, feature mapping, threshold rule, full target population and
metrics. The recreated source model's freeze hash was recorded before target
scoring. TRUST labels and scores did not select or change the model or cutoff.
One pass scored all rows, with no exclusions. This is a supplementary binary
Stage 1 transfer, outside the E1 sample denominator. It does not modify the
SIMARGL2021 public `LABEL` denominator or the separately reported SIMARGL2022
`ALERT` result.

The result is strongly negative: FNR 99.6417%, recall 0.3583%, FPR 0.2168%,
ROC-AUC 0.5951. An initial score was followed by the same frozen run after
adding a scorer source hash; the primary, per-category and exact-vector
sensitivity metrics matched exactly. That rerun is only a provenance-bound
re-execution, not an independent replication. Full per-category counts,
exact-vector sensitivity and timing are in the linked report and JSON. This transfer metric is evidence
against generalizing the frozen source model to this target; it is not a
multiclass result, Stage 2 evaluation, packet-level faithfulness claim, or live
IDS validation.
