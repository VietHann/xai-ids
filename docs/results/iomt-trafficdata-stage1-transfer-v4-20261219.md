# IoMT-TrafficData v4: frozen Stage 1 transfer diagnostic

## Scope and gate

CICFlowMeter 4.0 was run on all ten predeclared IoMT-TrafficData v1.0.0 IP captures. A source-level audit found that the exact pinned IPv4 parser assigns protocol, port and payload only for TCP/UDP; five Net Scan ICMP rows therefore became protocol 0 with all 15 frozen CICIDS features equal to zero. Protocol v4 excluded those five rows before model scoring. The other **1,984,969 rows** were scored once by each frozen CICIDS LightGBM E1 seed (42–46), with the source-only transform and validation-selected thresholds unchanged. No target labels were joined, and no model was fit or tuned on the target.

The five excluded rows remain in the 1,984,974-row inventory and are reported separately. The v3 gate failure is retained as historical evidence; v4 is a post-hoc exploratory amendment made before scoring. This does not make IoMT an independent confirmatory holdout.

## Capture-level alert fractions

Fractions are **alerted rows / eligible rows**, summarized as mean ± sample SD across the five frozen model seeds. Seed variation is descriptive and is not a confidence interval or five independent target captures. These are not FPR/recall estimates: capture names are scenario labels and do not provide per-flow ground truth.

| Capture / publisher scenario | CFM rows | Scored rows | Excluded rows | Alert fraction mean ± SD |
|---|---:|---:|---:|---:|
| ARP Spoofing 01 | 187 | 187 | 0 | 2.78% ± 0.96 pp |
| ARP Spoofing 02 | 208 | 208 | 0 | 4.42% ± 0.86 pp |
| Apache Killer | 143,302 | 143,302 | 0 | 16.30% ± 21.36 pp |
| CAM Table Overflow | 101 | 101 | 0 | 16.83% ± 0.00 pp |
| IP-Based Normal Capture | 18,472 | 18,472 | 0 | 5.18% ± 2.49 pp |
| MQTT Malaria | 4,980 | 4,980 | 0 | 72.11% ± 17.84 pp |
| Net Scan | 1,637,265 | 1,637,260 | 5 | 36.67% ± 18.97 pp |
| RUDY | 119,864 | 119,864 | 0 | 16.70% ± 22.84 pp |
| Slow Loris | 41,113 | 41,113 | 0 | 21.83% ± 27.45 pp |
| Slow Read | 19,482 | 19,482 | 0 | 46.44% ± 0.02 pp |

Do not pool across scenarios: capture supports differ by several orders of magnitude, only one publisher Normal capture exists, and there is no verified flow-level label join. In particular, the Normal capture's alert fraction is descriptive contamination under this feature extractor, not an estimated false-positive rate. Large seed variation on some scenarios also shows that the frozen source models do not transfer uniformly.

## Reproducibility

- Detailed aggregate-only scorer output SHA-256: `bd422af34fe2cee70fce652d688f39334422c4368541bfa1e7c8b3b554b18f5d`.
- Scorer source SHA-256: `d9a4495fb8cb6bcefa955416d26b33222d65ac006534f54b7ab81555894a1cf7`.
- Frozen v4 protocol SHA-256: `fe32bf06b2b8d7d44e0db1aaab4a7bdcb49e5cbe0734daf681fdbd6c4dadaea8`.
- Score-blind v4 audit SHA-256: `c993a1f3fcdcc75bb0c5120cd37ad25da309df63cfdcecb0c0c54ab5f6624d51`.
- [Full run receipt](iomt-trafficdata-stage1-transfer-v4-run-receipt-20261219.json) includes per-seed alert counts and score distributions, model/bundle/threshold hashes, transform identity and all capture/output hashes.
- Rebuild the score-blind gate from the pinned local data/source with `python3 scripts/audit_iomt_cfm_output_v4.py --out docs/results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json`.
- Rerun with `scripts/local.sh run python scripts/score_iomt_stage1_transfer.py --protocol docs/iomt-trafficdata-transfer-protocol-v4.md --extraction-audit docs/results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json --out /work/iomt-trafficdata-stage1-transfer-v4-20261219.json`.

This result does not alter the SIMARGL2021 `LABEL` primary denominator. It cannot establish independently adjudicated capture/session holdout, operational ICMP feature validity, XAI faithfulness, SOC utility, live IDS performance or an SLA. See the [v4 protocol](../iomt-trafficdata-transfer-protocol-v4.md), [v4 audit receipt](iomt-trafficdata-cfm-extraction-audit-v4-20261219.json), and [score-blind parser finding](iomt-trafficdata-protocol-zero-mismatch-20261219.md).
