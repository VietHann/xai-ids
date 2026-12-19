#!/usr/bin/env python3
"""Create a traceable text-only correction of the grouped-vector SIMARGL E6 JSON."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = REPO / "docs/results/e6-stage1-simargl-grouped-vector/result.json"
OLD_SCOPE = (
    "SIMARGL2021 public-LABEL unique-vector stratified random split after "
    "full-archive label-conflict curation; not capture holdout"
)
OLD_LIMITATION = (
    "SIMARGL public-LABEL inherited pre-split full-archive label-conflict curation; "
    "this random unique-vector split is not an independent capture."
)
NEW_SCOPE = (
    "SIMARGL2021 public-LABEL grouped-vector random split; conflicting-label "
    "feature vectors retained within one partition; not capture/session holdout"
)
NEW_LIMITATION = (
    "SIMARGL public-LABEL uses grouped-vector split; 2,773 conflicting-label "
    "vector groups are retained within one partition; this random-vector split "
    "is not an independent capture/session holdout."
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def display_path(path: Path) -> str:
    try:
        return path.relative_to(REPO).as_posix()
    except ValueError:
        return path.as_posix()


def canonical_metrics(value: dict) -> bytes:
    """Hash the full artifact except the two corrected descriptive strings."""
    preserved = copy.deepcopy(value)
    del preserved["test_scope"]
    preserved["limitations"][-1] = "<metadata correction excluded>"
    return json.dumps(preserved, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def build(source: Path, corrected: Path, receipt: Path) -> dict:
    source = source.resolve()
    corrected = corrected.resolve()
    receipt = receipt.resolve()
    if source in (corrected, receipt) or corrected == receipt:
        raise ValueError("Source, corrected artifact, and receipt must use separate paths")
    raw = source.read_bytes()
    original = json.loads(raw)
    result = copy.deepcopy(original)
    limitations = result.get("limitations")
    if result.get("dataset") != "simargl2021-public-LABEL":
        raise ValueError("Unexpected E6 dataset identity")
    if result.get("test_scope") != OLD_SCOPE:
        raise ValueError("Source test_scope is not the known stale metadata")
    if not isinstance(limitations, list) or not limitations or limitations[-1] != OLD_LIMITATION:
        raise ValueError("Source limitation is not the known stale metadata")
    if result.get("scope") != (
        "Stage 1 LIME on routed test alerts; fidelity evaluated on genuine validation vectors"
    ):
        raise ValueError("Unexpected analysis scope")

    before_metrics = digest(canonical_metrics(original))
    result["test_scope"] = NEW_SCOPE
    result["limitations"][-1] = NEW_LIMITATION
    after_metrics = digest(canonical_metrics(result))
    if before_metrics != after_metrics:
        raise RuntimeError("Non-descriptive result content changed")

    corrected_bytes = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    corrected.parent.mkdir(parents=True, exist_ok=True)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    corrected.write_bytes(corrected_bytes)
    audit = {
        "schema_version": 1,
        "correction": "descriptive-metadata-only",
        "source_path": display_path(source),
        "source_sha256": digest(raw),
        "correction_script_sha256": digest(Path(__file__).read_bytes()),
        "correction_script_path": display_path(Path(__file__).resolve()),
        "corrected_path": display_path(corrected),
        "corrected_sha256": digest(corrected_bytes),
        "fields_changed": ["test_scope", "limitations[-1]"],
        "old_values": {"test_scope": OLD_SCOPE, "limitations[-1]": OLD_LIMITATION},
        "new_values": {"test_scope": NEW_SCOPE, "limitations[-1]": NEW_LIMITATION},
        "all_other_content_sha256_before_after": before_metrics,
        "result_metrics_or_provenance_modified": False,
    }
    receipt.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--corrected", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.source, args.corrected, args.receipt)
    print(json.dumps({key: result[key] for key in (
        "source_sha256", "corrected_sha256", "all_other_content_sha256_before_after"
    )}, sort_keys=True))


if __name__ == "__main__":
    main()
