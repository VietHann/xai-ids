# IoT-23 PCAP extraction, label alignment, and transfer audit (17–18/12/2026)

## Scope and data source

IoT-23 v1 is a supplemental external PCAP source. It does not change the three
dataset E1 denominator. The [official dataset page](https://www.stratosphereips.org/datasets-iot23)
says each scenario includes the original PCAP and `conn.log.labeled`; labels
were assigned by an analyst using flow rules. The dataset [FAQ](https://www.stratosphereips.org/datasets-faq)
says citation is sufficient for use, and the [Zenodo record](https://zenodo.org/records/4743746)
identifies CC BY 4.0. Cite Garcia, Parmisano, and Erquiaga (2020),
<https://doi.org/10.5281/zenodo.4743746>.

Only two PCAP/log pairs were downloaded into ignored `.local/data`; no archive
or malware binary was downloaded:

| Capture | File | Bytes | SHA-256 |
|---|---|---:|---|
| CTU-IoT-Malware-Capture-34-1 | PCAP | 126,317,980 | `92ec7e2f6658ee4b007d0b816986c46cc0338bc5e2bec6ceaaca566c695e4699` |
| CTU-IoT-Malware-Capture-34-1 | Zeek labels | 2,926,718 | `d69e49b2aae8c1bd33286936531658202dec47d989f0439bad3f8be180467a6e` |
| CTU-IoT-Malware-Capture-8-1 | PCAP | 2,098,362 | `80dcc2602519479ddcde889fa902fee19a76696630811452f8df38888af894f2` |
| CTU-IoT-Malware-Capture-8-1 | Zeek labels | 1,431,000 | `4877ca8f0f01902fbd18d28b7d06cb3d0be082355b7f2c8862c9deef1782eb8a` |

The two publisher logs contain 23,145 and 10,403 well-formed rows respectively,
with unique UIDs. The first capture has Benign, C&C, DDoS, and horizontal
port-scan labels. The second contains 2,181 Benign and 8,222 C&C rows, matching
the [publisher's scenario table](https://www.stratosphereips.org/datasets-iot23).

## Reproduced feature extraction and conservative label alignment

The first CICFlowMeter attempt failed because the container lacked `libpcap`
and the launcher was invoked outside its `bin` directory. Installing
`libpcap-dev` and launching from `/app/bin` fixed the environment. The tested
extractor is CICFlowMeter 4.0; JAR SHA-256
`dcdf25f5ad920fceecde780b7a241eef746add2abe5483ebf1b45e0219e4e1e2`, Linux
`libjnetpcap.so` SHA-256
`93d8c8c53a63e448f82e778791a0a725d1345a4c80c9d7334f7c9f8067688a49`. It ran
in `maven:3.9.9-eclipse-temurin-8` with `libpcap-dev`, launched from `bin`.
It extracted 233,865 packets from capture 34 and 23,623 packets from capture 8;
all were accepted by the extractor. The resulting CSVs contain 6,634 and 4,213
rows. CICFlowMeter's `Label` column was `NeedManualLabel` throughout and was
ignored.

The [join audit script](../../scripts/audit_iot23_cfm_join.py) maps rows by a
canonical bidirectional IP/port tuple, protocol, and time-interval overlap. It
allows 0.51 seconds around interval edges because the CICFlowMeter timestamp is
rounded to whole seconds. It keeps a row only if every overlapping publisher
record has the same binary and detailed label, no Zeek UID is reused by another
kept CICFlowMeter row, and at most three Zeek records overlap one CICFlowMeter
row. This is an **exploratory label-homogeneous alignment**, not a one-to-one
reproduction of publisher flows.

| Capture | CICFlowMeter rows | Kept mapped rows | Benign | Malicious | Main detail |
|---|---:|---:|---:|---:|---|
| Capture 34-1 | 6,634 | 4,107 | 742 | 3,365 | 3,363 C&C; 1 DDoS; 1 port scan |
| Capture 8-1 | 4,213 | 2,498 | 1,503 | 995 | 995 C&C |

No kept row had conflicting labels. Capture 8 has 654 CICFlowMeter rows without
an interval match and 1,061 rejected for overlapping more than three Zeek
records; no Zeek UID was reused. Machine-readable join receipts:
[capture 34](iot23-ctu34-pcap-join-20261217.json) and
[capture 8](iot23-ctu8-pcap-join-20261217.json).

## Independent-capture Stage 1 transfer

I ran source-only transfer to capture 8 and later extended it to capture 34.
Both are exploratory PCAP captures; neither changes the E1 denominator. The
five LightGBM models use the
existing CICIDS-2017 train/validation artifact and seven registered common
CICFlowMeter features. Fit and early stopping use source train/validation;
each seed's operating threshold is selected on CICIDS validation at FPR ≤ 1%.
IoT-23 labels are used for post-fit metrics only. Capture 8 was selected after
the data preflight established that it had both classes and a small PCAP, so
this is exploratory evidence, not a preregistered confirmatory test. Capture 34
was also selected from the same preflight inventory and must be interpreted
under the same limitation.

On 2,498 mapped flows (1,503 Benign, 995 C&C), all five seeds missed every C&C
flow and raised 844 alerts, all false positives:

- FNR **100%** (995/995), recall **0%**.
- FPR **56.15%** (844/1,503).
- ROC-AUC **0.0877 ± 0.1961** and average precision **0.4269 ± 0.0638**.
- CICIDS validation FPR was 0.39–0.41% and FNR 1.16–1.20% across seeds.

This is a sharply negative external transfer result. It does not evaluate the
15-feature E1 checkpoint, Stage 2, or production. See the
[per-seed transfer receipt](iot23-ctu8-transfer-20261217.json).

### Capture 34-1

The second capture retained 4,107 mapped flows: 742 Benign and 3,365
Malicious. The malicious set is dominated by 3,363 C&C rows; DDoS and
`PartOfAHorizontalPortScan` each have support 1, which is too small for a
family-level conclusion. The same five frozen source-only seeds produced:

| Metric | Mean ± sample SD |
| --- | ---: |
| FPR | 8.49% ± 0.00 pp (63/742 benign rows) |
| FNR | 100.00% ± 0.00 pp (3,365/3,365 malicious rows) |
| Recall at frozen threshold | 0.00% ± 0.00 pp |
| ROC-AUC | 0.4438 ± 0.1129 |
| Average precision | 0.8654 ± 0.0310 |

The high average precision reflects that 82% of mapped rows are labelled
Malicious; it does not change the frozen-threshold result of zero detected
attacks. Source-validation FPR stayed 0.39–0.41% and FNR 1.16–1.20%; the
target FPR is therefore well above the 1% source-validation budget. All seeds
alerted on the same 63 benign rows and missed every malicious row. This is a
strongly negative transfer result for this selected capture, with flow-label
alignment and extractor differences still limiting inference. See the
[five-seed transfer receipt](iot23-ctu34-transfer-20261218.json).

The source-only post-score diagnostic replays all five saved model hashes and
confusion/AUC/AP values. It reports descriptive PSI up to 4.89 for Max Packet
Length and 4.53 for Total Length of Fwd Packets. TreeSHAP raw-margin additivity
error is at most 4.62×10⁻¹⁴; Packet Length Std ranks first among false-positive
attributions for every seed. These diagnose the frozen models' score behavior,
not causal reasons or analyst value. See the
[diagnostic receipt](iot23-ctu34-diagnostic-20261218.json).

## Frozen 15-feature E1 checkpoint transfer follow-up

The first Capture 34 transfer above trained five new models using only the
seven features shared with CICIDS source columns; it did not score the saved
15-feature Stage 1 bundles. I later retained `Dst Port` in a second label-join
output and evaluated the saved CICIDS seed 42–46 bundles with the complete
registered E1 feature set. The new output preserves all 4,107 prior mapped
rows: every common field, label, detail label, and row order matches the earlier
join; `Dst Port` is the only added column. The join procedure, support counts,
publisher labels, and reused-UID exclusions are otherwise unchanged.

The runner verifies each bundle's model, threshold, transform, and source score
hashes; checks the six prepared train/validation/test array hashes against the
primary CICIDS E1 receipt; replays saved validation and test scores bitwise; and
confirms each seed's source FPR/FNR/counts and validation threshold match the
primary `runs.json` entry. That E1 receipt did not store model-file hashes, so
the verification binds these saved bundles through exact source-score replay
and matching E1 metrics rather than a direct model hash from the original run.
No target labels enter fitting, preprocessing, model choice, or threshold
selection. Each stored threshold remains the one selected on CICIDS validation
at FPR ≤ 1%.

On the same 4,107 mapped rows (742 Benign, 3,365 Malicious), frozen 15-feature
models achieved mean ± sample SD across five seeds:

| Metric | Mean ± SD |
|---|---:|
| FPR | **94.82% ± 0.20 pp** (702–706 false alarms / 742 Benign) |
| FNR | **0.76% ± 0.03 pp** (24–27 missed / 3,365 Malicious) |
| Recall | **99.24% ± 0.03 pp** |
| ROC-AUC | **0.7760 ± 0.1136** |
| Average precision | **0.9419 ± 0.0208** |

The high average precision is influenced by the 82% Malicious prevalence. The
operating-point result is a severe false-alarm failure: 94.6–95.1% of benign
flows are alerted even though source-validation FPR is 1.00% or less. Capture
34 has 3,363 C&C rows but only one DDoS and one horizontal-port-scan row; every
seed misses the single DDoS row and detects the single port-scan row, which is
not enough for family-level conclusions. The seed-level results, model hashes,
source replay evidence, and target support are in the
[15-feature transfer receipt](iot23-ctu34-e1-15feature-transfer-20261218.json);
the [expanded join receipt](iot23-ctu34-e1-15feature-join-20261218.json)
binds the added port column to the original PCAP and Zeek inputs.

Post-score PSI against CICIDS source training ranks `Init_Win_bytes_backward`
(6.01), `Max Packet Length` (4.89), and `Init_Win_bytes_forward` (4.81) highest.
These source-quantile-bin values describe distribution differences; they are
not causal explanations, a threshold-selection method, or proof of why the
false alarms occur. This transfer remains exploratory because Capture 34 was
selected after preflight, CICFlowMeter 4.0 may differ from the CICIDS source
extractor, and interval mapping is not one-to-one. It uses the E1 feature set
but is not part of the three-source E1 denominator, does not validate Stage 2
or live traffic, and does not close structural E6.

### Capture 8-1 follow-up

I repeated the same frozen-bundle procedure on the previously mapped Capture 8
rows, retaining `Dst Port`. All five CICIDS seed bundles produced the same
operating-point classification counts: **FPR 100%** (1,503/1,503 benign
flows alerted), **FNR 0%** (0/995 malicious missed), and ROC-AUC **0.4385**.
The per-seed score rankings are identical on this capture, so the reported
across-seed SD is zero; this is not evidence of model stability across an
independent population. Capture 8 contains only C&C attack rows, so it gives no
family breadth. These results and the expanded join are recorded in the
[Capture 8 transfer receipt](iot23-ctu8-e1-15feature-transfer-20261218.json)
and [join receipt](iot23-ctu8-e1-15feature-join-20261218.json). As with
Capture 34, this is a selected, post-preflight exploratory transfer using the
same interval-mapping and extractor caveats; it does not change E1 acceptance.

## Post-score shift and TreeSHAP diagnostic

All seven transfer features have high descriptive PSI against CICIDS source
training: Packet Length Mean **5.45**, Total Length of Fwd Packets **5.23**,
Max Packet Length **5.01**, Bwd Packet Length Mean **4.57**, Bwd Packet Length
Max **4.48**, Packet Length Std **4.31**, and Total Length of Bwd Packets
**2.81**. TreeSHAP raw-margin additivity error is at most **2.31×10⁻¹⁴**.
Packet Length Std has the largest mean absolute contribution among the false
positive explanations for every seed; byte/packet-length features dominate
several missed-attack summaries. These describe the fitted models, not causes.

The [post-score diagnostic JSON](iot23-ctu8-diagnostic-20261217.json) also
replays the saved models and confirms their confusion counts, AUC, and average
precision against the transfer receipt. PSI is descriptive and TreeSHAP is not
causal. The published CICIDS CSV extractor was not available for exact
reproduction in the earlier [CICIDS PCAP audit](e6-cicids-pcap-reproduction-pilot.md),
so network shift and extractor-version shift remain confounded here.

These results advance the external Stage 1 audit but do **not** close the E6
structural-perturbation gap. Label-homogeneous interval mapping, capture
selection after preflight, and extractor-version differences limit the claim;
packet-level label-preserving perturbations and faithfulness evaluation remain
open.
