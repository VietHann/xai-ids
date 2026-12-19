"""Compare current per-class feature rankings descriptively with XAI-IDS (2024) Tables 10-12."""
import argparse
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
PDF_SHA256 = "362eeb0cf2127124d1f962e4b19abfb31090b749754894c54a68f200646f8dea"
PDF_PAGE = 21
SIMARGL_ARTIFACT_RECEIPT = REPO / "docs/results/e5-stage1-lime/simargl2021-grouped-vector/artifact-receipt.json"
SIMARGL_E1_VERIFICATION_RECEIPT = REPO / "docs/results/e1-simargl2021-grouped-vector/verification-receipt.json"
SIMARGL_SUMMARY = REPO / "docs/results/e5-stage1-lime/simargl2021-grouped-vector/summary.json"
FEATURE_ALIASES = {
    "flowdurationms": "flowdurationmilliseconds",
    "initwinbytesfwd": "initwinbytesforward",
    "initwinbytesbwd": "initwinbytesbackward",
    "packedlengthstd": "packetlengthstd",
}

# Transcribed from Arreche et al. (2024), page 21, Tables 10-12.
REFERENCE = {
    "simargl2021-public-LABEL": {
        "table": 10,
        "classes": {
            "Normal": ["TCP_WIN_SCALE_IN", "TCP_WIN_MAX_OUT", "FLOW_DURATION_MS", "TCP_WIN_MIN_OUT", "TCP_WIN_MAX_IN"],
            "Denial of Service": ["TCP_WIN_SCALE_IN", "TCP_WIN_MIN_IN", "TCP_WIN_MAX_IN", "FLOW_DURATION_MS", "TCP_FLAGS"],
            "Port Scanning": ["TCP_WIN_SCALE_IN", "FLOW_DURATION_MS", "TCP_WIN_MAX_IN", "TCP_WIN_MAX_OUT", "TCP_WIN_MIN_IN"],
        },
    },
    "cicids-2017": {
        "table": 11,
        "classes": {
            "BENIGN": ["Destination Port", "Bwd Packet Length Mean", "Total Length of Bwd Packets", "Packet Length Std", "Init_Win_Bytes_Fwd"],
            "DoS/DDoS": ["Destination Port", "Packet Length Std", "Init_Win_Bytes_Bwd", "Total Length of Bwd Packets", "Bwd Packet Length Max"],
            "PortScan": ["Packet Length Mean", "Init_Win_Bytes_Fwd", "Packet Length Std", "Total Length Fwd Packets", "Average Packet Size"],
            "Bot": ["Destination Port", "Init_Win_Bytes_Bwd", "Init_Win_Bytes_Fwd", "Packet Length Std", "Packet Length Mean"],
            "Web Attack": ["Destination Port", "Init_Win_Bytes_Bwd", "Init_Win_bytes_Fwd", "Bwd Packet Length Mean", "Packed Length Std"],
            "Brute Force": ["Destination Port", "Init_Win_Bytes_Bwd", "Init_Win_bytes_Fwd", "Total Length of Fwd Packets", "Total Length of Bwd packets"],
            "Infiltration": ["Destination Port", "Init_Win_Bytes_Bwd", "Init_Win_bytes_Fwd", "Bwd Packet Length Mean", "Total Length of Fwd Packets"],
        },
    },
    "nsl-kdd": {
        "table": 12,
        "classes": {
            "Normal": ["dst_host_srv_count", "src_bytes", "dst_host_same_src_port_rate", "service_http", "hot"],
            "DoS": ["dst_host_serror_rate", "diff_srv_rate", "flag_S0", "serror_rate", "same_srv_rate"],
            "Probe": ["dst_host_serror_rate", "dst_host_same_src_port_rate", "dst_host_same_srv_rate", "src_bytes", "dst_bytes"],
            "R2L": ["count", "dst_host_same_src_port_rate", "dst_bytes", "hot", "dst_host_count"],
            "U2R": ["dst_host_count", "dst_host_srv_count", "dst_host_same_src_port_rate", "hot", "count"],
        },
    },
}


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_feature(value):
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    compact = re.sub(r"[^a-z0-9]", "", ascii_text)
    return FEATURE_ALIASES.get(compact, compact)


def top_features(rows):
    selected = [row["feature"] for row in rows[:5]]
    if len(selected) != 5 or len({canonical_feature(name) for name in selected}) != 5:
        raise ValueError("Expected five distinct ranked features")
    return selected


def source_for(dataset, label, artifacts):
    if dataset == "simargl2021-public-LABEL":
        row = artifacts[dataset]["global_routed_alerts_by_true_class"].get(label)
        if row is None:
            raise ValueError(f"Missing SIMARGL class in E5 receipt: {label}")
        return row["ranking"], row["routed_support"], "Stage 1 LightGBM TreeSHAP by true class among gate-routed vectors", "routed only; Normal rows are false positives"

    if label in {"Normal", "BENIGN"}:
        current_name = "Normal" if dataset == "nsl-kdd" else "BENIGN"
        row = artifacts[dataset]["stage1_all_by_true_class"].get(current_name)
        if row is None:
            raise ValueError(f"Missing Stage 1 class ranking: {dataset}/{current_name}")
        return row["ranking"], row["support"], "Stage 1 LightGBM binary TreeSHAP by true class", "all test rows of this true class"

    row = artifacts[dataset]["stage2_routed_by_true_class"].get(label)
    if row is None:
        raise ValueError(f"Missing Stage 2 class ranking: {dataset}/{label}")
    return row["ranking"], row["support"], "Stage 2 TabNet masks by true class", "only true-class rows routed by Stage 1"


def compare(reference_pdf, nsl_path, cicids_path, simargl_path=SIMARGL_SUMMARY,
            simargl_receipt_path=SIMARGL_ARTIFACT_RECEIPT,
            simargl_e1_receipt_path=SIMARGL_E1_VERIFICATION_RECEIPT):
    if sha256(reference_pdf) != PDF_SHA256:
        raise ValueError("The supplied reference PDF does not match the archived handoff copy")
    paths = {"nsl-kdd": nsl_path, "cicids-2017": cicids_path,
             "simargl2021-public-LABEL": simargl_path}
    artifacts = {name: json.loads(Path(path).read_text(encoding="utf-8")) for name, path in paths.items()}
    if (artifacts["nsl-kdd"].get("dataset") != "nsl-kdd"
            or artifacts["cicids-2017"].get("dataset") != "cicids-2017"
            or artifacts["simargl2021-public-LABEL"].get("dataset") != "RoEduNet-SIMARGL2021"
            or artifacts["nsl-kdd"].get("model_seed") != 42
            or artifacts["cicids-2017"].get("model_seed") != 42
            or artifacts["simargl2021-public-LABEL"].get("seeds") != [42, 43, 44, 45, 46]):
        raise ValueError("Unexpected result artifact dataset or seed scope")

    simargl_receipt = json.loads(Path(simargl_receipt_path).read_text(encoding="utf-8"))
    simargl_e1_receipt = json.loads(Path(simargl_e1_receipt_path).read_text(encoding="utf-8"))
    if (simargl_receipt.get("status") != "verified"
            or simargl_receipt.get("protocol") != "e5-simargl2021-grouped-vector-v1"
            or simargl_receipt.get("seed_count") != 5
            or simargl_receipt.get("source_schema") != "public-LABEL"
            or simargl_receipt.get("published_sha256", {}).get("summary.json") != sha256(simargl_path)
            or simargl_receipt.get("e1_manifest_sha256") != simargl_e1_receipt.get("result_manifest_sha256")
            or simargl_e1_receipt.get("status") != "verified"
            or simargl_e1_receipt.get("complete_runs") != 35):
        raise ValueError("SIMARGL RQ5 artifact is not bound to the verified grouped-vector E1/E5 receipts")

    rows = []
    for dataset, table in REFERENCE.items():
        for label, paper_features in table["classes"].items():
            local_rows, support, method, subset = source_for(dataset, label, artifacts)
            current_features = top_features(local_rows)
            ref_canonical = [canonical_feature(item) for item in paper_features]
            current_canonical = [canonical_feature(item) for item in current_features]
            shared = set(ref_canonical) & set(current_canonical)
            union = set(ref_canonical) | set(current_canonical)
            rows.append({
                "dataset": dataset,
                "reference_table": table["table"],
                "class": label,
                "reference_top5": paper_features,
                "local_top5": current_features,
                "overlap_features": [item for item in current_features if canonical_feature(item) in shared],
                "overlap_count": len(shared),
                "jaccard_at_5": len(shared) / len(union),
                "local_support": support,
                "local_seeds": artifacts[dataset].get("seeds", [artifacts[dataset].get("model_seed")]),
                "support_note": ("support is seed 42; feature ranking averages seeds 42-46"
                                 if dataset == "simargl2021-public-LABEL" else "support is seed 42"),
                "local_method": method,
                "local_subset": subset,
                "reference_feature_aliases_applied": [
                    {"reference": raw, "canonical": FEATURE_ALIASES[compact]}
                    for raw in paper_features
                    for compact in [re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode().lower())]
                    if compact in FEATURE_ALIASES
                ],
            })
    provenance = {
        "reference_citation": "Arreche, Guntur & Abdallah, XAI-IDS: Toward Proposing an Explainable Artificial Intelligence Framework for Enhancing Network Intrusion Detection Systems, Applied Sciences 14 (2024), 4170, doi:10.3390/app14104170",
        "reference_pdf_sha256": PDF_SHA256,
        "reference_page": PDF_PAGE,
        "reference_tables": [10, 11, 12],
        "source_json_sha256": {name: sha256(path) for name, path in paths.items()},
        "simargl_e5_artifact_receipt_sha256": sha256(simargl_receipt_path),
        "simargl_e1_manifest_sha256": simargl_receipt["e1_manifest_sha256"],
        "simargl_protocol": simargl_receipt["protocol"],
        "feature_name_normalization": "case and punctuation removed; explicit aliases for FLOW_DURATION_MS, Init_Win_Bytes_Fwd/Bwd, and the apparent Packed/Packet Length Std typo",
        "interpretation": (
            "Descriptive top-five feature-name overlap only. The paper table captions do not identify a single model or aggregation rule; "
            "local rankings mix binary LightGBM TreeSHAP and attack-only TabNet masks, use different subsets, and are not a reproduction or a quality score."
        ),
    }
    return rows, provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-pdf", type=Path, default=REPO / "docs/handoff-original/XAI-IDS.pdf")
    parser.add_argument("--nsl", type=Path, default=REPO / "docs/results/core-local-global-nsl-seed42.json")
    parser.add_argument("--cicids", type=Path, default=REPO / "docs/results/core-local-global-cicids-seed42.json")
    parser.add_argument("--simargl", type=Path,
                        default=REPO / "docs/results/e5-stage1-lime/simargl2021-grouped-vector/summary.json")
    parser.add_argument("--simargl-receipt", type=Path, default=SIMARGL_ARTIFACT_RECEIPT)
    parser.add_argument("--simargl-e1-receipt", type=Path, default=SIMARGL_E1_VERIFICATION_RECEIPT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows, provenance = compare(args.reference_pdf, args.nsl, args.cicids, args.simargl,
                               args.simargl_receipt, args.simargl_e1_receipt)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "provenance": provenance, "comparisons": rows}
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                        encoding="utf-8")
    csv_path = args.out.with_suffix(".csv")
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        fields = ["dataset", "reference_table", "class", "overlap_count", "jaccard_at_5",
                  "local_support", "local_seeds", "support_note", "local_method", "local_subset",
                  "reference_top5", "local_top5", "overlap_features"]
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({"dataset": row["dataset"], "reference_table": row["reference_table"],
                             "class": row["class"], "overlap_count": row["overlap_count"],
                             "jaccard_at_5": row["jaccard_at_5"], "local_support": row["local_support"],
                             "local_seeds": ";".join(map(str, row["local_seeds"])),
                             "support_note": row["support_note"],
                             "local_method": row["local_method"], "local_subset": row["local_subset"],
                             "reference_top5": "; ".join(row["reference_top5"]),
                             "local_top5": "; ".join(row["local_top5"]),
                             "overlap_features": "; ".join(row["overlap_features"])})
    print(json.dumps({"json": str(args.out), "csv": str(csv_path),
                      "class_rows": len(rows),
                      "overlap_by_class": {f"{r['dataset']} / {r['class']}": r["overlap_count"]
                                           for r in rows}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
