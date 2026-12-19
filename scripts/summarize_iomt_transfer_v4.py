#!/usr/bin/env python3
"""Validate aggregate-only IoMT v4 scores and write a provenance summary."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics

CAPTURES = (
    "ARP Spoofing 01", "ARP Spoofing 02", "Apache Killer", "CAM Table Overflow",
    "IP-Based Normal Capture", "MQTT Malaria", "Net Scan", "RUDY", "Slow Loris", "Slow Read",
)
SEEDS = [42, 43, 44, 45, 46]
EXPECTED_ROWS = 1_984_974
EXPECTED_SCORED_ROWS = 1_984_969
EXPECTED_EXCLUDED_ROWS = 5


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def summarize(result: dict, *, result_sha256: str,
              scorer_source_sha256: str) -> tuple[dict, str]:
    if result.get("status") != "completed_exploratory_capture_level_external_transfer":
        raise ValueError("Expected completed v4 exploratory scorer output")
    if result.get("protocol_version") != "v4-posthoc-declared-unsupported-icmp-exclusion":
        raise ValueError("Unexpected transfer protocol version")
    if result.get("primary_denominator_changed") is not False:
        raise ValueError("Supplemental transfer must not change the primary denominator")
    if result.get("label_join", {}).get("classification_metrics_emitted") is not False:
        raise ValueError("This dataset has no approved flow-level classification metrics")
    captures = result.get("captures", [])
    if [item.get("capture_id") for item in captures] != list(CAPTURES):
        raise ValueError("Capture inventory/order differs from the frozen source manifest")
    models = result.get("source_models", [])
    if [item.get("seed") for item in models] != SEEDS:
        raise ValueError("Expected exactly the five frozen CICIDS E1 seed models")

    report_rows = []
    total_rows = total_scored = total_excluded = 0
    for capture in captures:
        counts = capture["row_counts"]
        if counts["rows"] != counts["scored_rows"] + counts["rejected_rows"]:
            raise ValueError(f"Row accounting mismatch: {capture['capture_id']}")
        if counts["rejected_rows"] != counts["rejected_unsupported_protocol"]:
            raise ValueError(f"Unexpected rejected-row reason: {capture['capture_id']}")
        if any(counts[key] for key in (
            "rejected_non_numeric", "rejected_nonfinite", "rejected_missing",
        )):
            raise ValueError(f"Unexpected malformed feature rows: {capture['capture_id']}")
        expected_excluded = 5 if capture["capture_id"] == "Net Scan" else 0
        if counts["rejected_unsupported_protocol"] != expected_excluded:
            raise ValueError(f"Unsupported-protocol exclusions differ from v4: {capture['capture_id']}")
        per_seed = capture.get("per_seed", [])
        if [row.get("seed") for row in per_seed] != SEEDS:
            raise ValueError(f"Seed score inventory incomplete: {capture['capture_id']}")
        for row in per_seed:
            if row["alert_count"] < 0 or row["alert_count"] > counts["scored_rows"]:
                raise ValueError(f"Invalid alert count: {capture['capture_id']}")
            if row["alert_fraction"] != row["alert_count"] / counts["scored_rows"]:
                raise ValueError(f"Alert fraction does not match counts: {capture['capture_id']}")
        fractions = [row["alert_fraction"] for row in per_seed]
        mean = statistics.fmean(fractions)
        sd = statistics.stdev(fractions)
        if abs(mean - capture["alert_fraction_across_model_seeds"]["mean"]) > 1e-12:
            raise ValueError(f"Alert-fraction mean mismatch: {capture['capture_id']}")
        if abs(sd - capture["alert_fraction_across_model_seeds"]["sd_sample"]) > 1e-12:
            raise ValueError(f"Alert-fraction SD mismatch: {capture['capture_id']}")
        total_rows += counts["rows"]
        total_scored += counts["scored_rows"]
        total_excluded += counts["rejected_rows"]
        report_rows.append({
            "capture_id": capture["capture_id"],
            "publisher_scenario": capture["publisher_scenario"],
            "rows": counts["rows"],
            "scored_rows": counts["scored_rows"],
            "excluded_unsupported_protocol_rows": counts["rejected_unsupported_protocol"],
            "alert_fraction_mean_across_five_model_seeds": mean,
            "alert_fraction_sample_sd_across_five_model_seeds": sd,
            "alerts_by_seed": [
                {"seed": row["seed"], "alert_count": row["alert_count"],
                 "alert_fraction": row["alert_fraction"]}
                for row in per_seed
            ],
        })
    if (total_rows, total_scored, total_excluded) != (
        EXPECTED_ROWS, EXPECTED_SCORED_ROWS, EXPECTED_EXCLUDED_ROWS,
    ):
        raise ValueError(
            f"Total row accounting mismatch: rows={total_rows}, scored={total_scored}, excluded={total_excluded}"
        )

    summary = {
        "schema_version": 1,
        "status": "validated_aggregate_only_capture_level_diagnostic",
        "protocol_version": result["protocol_version"],
        "protocol_sha256": result["protocol_sha256"],
        "v4_score_blind_audit_sha256": result["extraction_audit_sha256"],
        "source_manifest_sha256": result["source_manifest_sha256"],
        "audit_source_sha256": sha256(Path(__file__).with_name("audit_iomt_cfm_output_v4.py")),
        "scorer_source_sha256": scorer_source_sha256,
        "scorer_output_sha256": result_sha256,
        "scorer_output_receipt": "results/iomt-trafficdata-stage1-transfer-v4-run-receipt-20261219.json",
        "capture_count": len(report_rows),
        "model_seeds": SEEDS,
        "row_accounting": {
            "raw_cfm_rows": total_rows,
            "scored_rows": total_scored,
            "excluded_unsupported_icmp_rows": total_excluded,
        },
        "primary_denominator_changed": False,
        "per_flow_labels_joined": False,
        "classification_metrics_emitted": False,
        "captures": report_rows,
        "limits": result["limits"],
    }
    lines = [
        "# IoMT-TrafficData v4: frozen Stage 1 transfer diagnostic",
        "",
        "## Scope and gate",
        "",
        "CICFlowMeter 4.0 was run on all ten predeclared IoMT-TrafficData v1.0.0 IP captures. A source-level audit found that the exact pinned IPv4 parser assigns protocol, port and payload only for TCP/UDP; five Net Scan ICMP rows therefore became protocol 0 with all 15 frozen CICIDS features equal to zero. Protocol v4 excluded those five rows before model scoring. The other **1,984,969 rows** were scored once by each frozen CICIDS LightGBM E1 seed (42–46), with the source-only transform and validation-selected thresholds unchanged. No target labels were joined, and no model was fit or tuned on the target.",
        "",
        "The five excluded rows remain in the 1,984,974-row inventory and are reported separately. The v3 gate failure is retained as historical evidence; v4 is a post-hoc exploratory amendment made before scoring. This does not make IoMT an independent confirmatory holdout.",
        "",
        "## Capture-level alert fractions",
        "",
        "Fractions are **alerted rows / eligible rows**, summarized as mean ± sample SD across the five frozen model seeds. Seed variation is descriptive and is not a confidence interval or five independent target captures. These are not FPR/recall estimates: capture names are scenario labels and do not provide per-flow ground truth.",
        "",
        "| Capture / publisher scenario | CFM rows | Scored rows | Excluded rows | Alert fraction mean ± SD |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in report_rows:
        mean = 100 * row["alert_fraction_mean_across_five_model_seeds"]
        sd = 100 * row["alert_fraction_sample_sd_across_five_model_seeds"]
        lines.append(
            f"| {row['capture_id']} | {row['rows']:,} | {row['scored_rows']:,} | "
            f"{row['excluded_unsupported_protocol_rows']} | {mean:.2f}% ± {sd:.2f} pp |"
        )
    lines += [
        "",
        "Do not pool across scenarios: capture supports differ by several orders of magnitude, only one publisher Normal capture exists, and there is no verified flow-level label join. In particular, the Normal capture's alert fraction is descriptive contamination under this feature extractor, not an estimated false-positive rate. Large seed variation on some scenarios also shows that the frozen source models do not transfer uniformly.",
        "",
        "## Reproducibility",
        "",
        f"- Detailed aggregate-only scorer output SHA-256: `{result_sha256}`.",
        f"- Scorer source SHA-256: `{scorer_source_sha256}`.",
        f"- Frozen v4 protocol SHA-256: `{result['protocol_sha256']}`.",
        f"- Score-blind v4 audit SHA-256: `{result['extraction_audit_sha256']}`.",
        "- [Full run receipt](iomt-trafficdata-stage1-transfer-v4-run-receipt-20261219.json) includes per-seed alert counts and score distributions, model/bundle/threshold hashes, transform identity and all capture/output hashes.",
        "- Rebuild the score-blind gate from the pinned local data/source with `python3 scripts/audit_iomt_cfm_output_v4.py --out docs/results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json`.",
        "- Rerun with `scripts/local.sh run python scripts/score_iomt_stage1_transfer.py --protocol docs/iomt-trafficdata-transfer-protocol-v4.md --extraction-audit docs/results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json --out /work/iomt-trafficdata-stage1-transfer-v4-20261219.json`.",
        "",
        "This result does not alter the SIMARGL2021 `LABEL` primary denominator. It cannot establish independently adjudicated capture/session holdout, operational ICMP feature validity, XAI faithfulness, SOC utility, live IDS performance or an SLA. See the [v4 protocol](../iomt-trafficdata-transfer-protocol-v4.md), [v4 audit receipt](iomt-trafficdata-cfm-extraction-audit-v4-20261219.json), and [score-blind parser finding](iomt-trafficdata-protocol-zero-mismatch-20261219.md).",
        "",
    ]
    return summary, "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--json-out", type=Path, required=True)
    parser.add_argument("--report-out", type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.result.read_text(encoding="utf-8"))
    summary, report = summarize(
        payload, result_sha256=sha256(args.result),
        scorer_source_sha256=sha256(Path(__file__).with_name("score_iomt_stage1_transfer.py")),
    )
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.report_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.report_out.write_text(report, encoding="utf-8")
    print(json.dumps({"status": summary["status"], "capture_count": summary["capture_count"],
                      "scored_rows": summary["row_accounting"]["scored_rows"],
                      "excluded_rows": summary["row_accounting"]["excluded_unsupported_icmp_rows"],
                      "json": str(args.json_out), "report": str(args.report_out)}, sort_keys=True))


if __name__ == "__main__":
    main()
