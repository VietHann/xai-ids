# IoT-23 v2 Capture 21 frozen CICIDS checkpoint transfer

**Supplementary exploratory external transfer; outside E1 and E6 denominators.**
Capture selection and threshold policy were recorded in the
[protocol lock](../iot23-v2-capture-transfer-protocol.md) before downloading the
selected PCAP/label log or reading target predictions. The protocol was written
after other IoT-23 analysis had begun, so this is not a preregistered
confirmatory test. The dataset publisher describes v2 as a work-in-progress
revision with improved labels and expert labeling; see the [official v2
index](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/) and
[Capture 21 source page](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-21-1/).

## Inputs and flow/label mapping

- Selected scenario: `CTU-IoT-Malware-Capture-21-1` (Torii), 3.87 MiB PCAP.
  SHA-256 `40b6928cedcda03fe5ded8a9994ec007a6d784028f37cbc00bbe3a26a7893023`.
- Expert-labeled Zeek `conn.log.labeled`: 428,943 bytes, SHA-256
  `b63db259aead078f50fc150aa97ace4d1f69576e1245334962759d978ce437eb`.
- CICFlowMeter 4.0 JAR SHA-256
  `dcdf25f5ad920fceecde780b7a241eef746add2abe5483ebf1b45e0219e4e1e2`; Linux
  jnetpcap SHA-256
  `93d8c8c53a63e448f82e778791a0a725d1345a4c80c9d7334f7c9f8067688a49`. It ran
  in the local `xai-ids:cfm-e6` Docker image (Java 8; 2 vCPU, 7 GiB). A clean
  rerun of the same extractor produced a byte-identical CFM CSV.
- CFM emitted 3,568 data rows. The publisher log contains 3,286 labeled Zeek
  connections. The conservative bidirectional tuple + inclusive interval join
  found 1,564 initial candidates, removed 711 candidates with reused Zeek UIDs,
  and retained 853 label-homogeneous rows: 849 Benign and 4 Malicious
  (`C&C-Torii`). There were 2,004 CFM rows without an interval overlap.
  Destination Port was retained, enabling all 15 registered E1 features.
- Join details and hashes are in the
  [machine-readable join receipt](iot23-v2-capture21-join-20261218.json).
  This is not a one-to-one flow reconstruction: only 23.9% of CFM rows were
  mapped, and four malicious rows cannot support a family-level estimate.

## Frozen model result

The five saved CICIDS-2017 E1 LightGBM bundles (seeds 42–46) were replayed and
source-bound to their existing E1 receipts, then applied with the source
MaxAbs transforms and each seed's unchanged threshold. No IoT-23 v2 target
labels entered fitting, scaling, model selection, or threshold selection.

| Seed | FP / 849 benign | FPR | FN / 4 malicious | FNR | ROC-AUC |
|---:|---:|---:|---:|---:|---:|
| 42 | 765 | 90.11% | 0 | 0% | 0.0989 |
| 43 | 775 | 91.28% | 0 | 0% | 0.0883 |
| 44 | 767 | 90.34% | 0 | 0% | 0.0989 |
| 45 | 765 | 90.11% | 4 | 100% | 0.0989 |
| 46 | 765 | 90.11% | 0 | 0% | 0.1331 |
| Mean ± sample SD | — | **90.39% ± 0.51 pp** | — | **20.0% ± 44.72 pp** | **0.1037 ± 0.0171** |

Mean average precision was **0.00523 ± 0.00010**. With only four mapped malicious
rows, one seed's all-missed outcome changes FNR by 100 percentage points; the
across-seed SD is not a confidence interval over independent captures. The
large benign alert rate and very low ranking performance are unfavorable, but
this small mapped support is insufficient to quantify Torii detection reliably.
The per-seed counts, source verification, thresholds, and runtime are in the
[transfer receipt](iot23-v2-capture21-transfer-20261218.json).

## Limits

This is one small capture selected by a resource-bounded protocol after the
broader study began. The interval join loses most CFM rows and is not a
publisher-provided one-to-one feature/label map. Domain shift is confounded
with CICFlowMeter/version and feature-calculation differences. This result
cannot change the three-source E1 denominator, validate other attack families,
close E6 faithfulness, or establish a live IDS/SLA. Do not tune from this
capture or use the four mapped attack rows as a confirmatory performance claim.
