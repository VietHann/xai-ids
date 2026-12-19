# IoMT-TrafficData transfer v3 — 2026-12-19

## Outcome

The post-hoc exploratory CICFlowMeter 4.0 extraction completed for all ten
predeclared IoMT-TrafficData v1.0.0 captures on a separate Colab CPU high-RAM
runtime. The extraction produced 1,984,974 CSV data rows. The score-blind
semantic gate **failed**, so no CICIDS model was loaded and no target score or
alert metric was produced.

Nine captures passed the selected IP-protocol and Stage 1 feature checks.
Net Scan contains five rows with `Protocol=0`; all five have source/destination
port zero, 40–50 packets in each direction, and zero total packet bytes. A
separate score-blind check of the hash-pinned raw-IP PCAP found no packet with
IP protocol field 0 (3,287,764 packets parsed; no malformed/non-IP records).
This mismatch corroborates the frozen gate failure; it does not identify which
source packets CFM grouped into those rows. They were not dropped or scored.

The initial audit also reported one extra flow in the CFM completion count for
each file. Review of the pinned `Cmd.readPcapFile` behavior showed that CFM's
`countLines()` count includes the CSV header. The corrected score-blind audit
compares logged line count to CSV data rows plus one; this removes the false
mismatch without changing any extracted data. See the hash-bound v3 audit
receipt for the per-capture counts, feature checks, input/output hashes, and
remaining failure.

## Reproducibility artifacts

- Frozen exploratory procedure: [v3 protocol](../iomt-trafficdata-transfer-protocol-v3.md)
- Score-blind receipt: [v3 extraction audit](iomt-trafficdata-cfm-extraction-audit-v3-20261219.json)
- Protocol-zero source check: [report and aggregate receipt](iomt-trafficdata-protocol-zero-mismatch-20261219.md)
- Original source inventory: [source manifest](iomt-trafficdata-source-manifest.json)
- Converter: [`convert_iomt_pcap_ip_to_raw.py`](../../scripts/convert_iomt_pcap_ip_to_raw.py)
- Direct CFM runner: [`IoMTDirectCfmRunner.java`](../../scripts/IoMTDirectCfmRunner.java)
- Audit gate: [`audit_iomt_cfm_output_v3.py`](../../scripts/audit_iomt_cfm_output_v3.py)
- Scorer guard and capture-level scorer: [`score_iomt_stage1_transfer.py`](../../scripts/score_iomt_stage1_transfer.py)

The raw captures, converted PCAPs, flow CSVs, and Colab logs remain under
`.local/data/` and are not part of the aggregate handoff. The source PCAPs are
public and hash-pinned. This protocol was selected after v1/v2 extraction
failures, remains exploratory, and does not change the SIMARGL2021 `LABEL`
primary E1 denominator. SIMARGL2022 `ALERT` remains separately reported.

This attempt does not establish independent capture/session holdout, E6
structural faithfulness, SOC review, live IDS performance, or SLA acceptance.
