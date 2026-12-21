import hashlib
import json
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package_research_results as package  # noqa: E402


def stub_git_show(monkeypatch, repo, matching_commit="abcdef0"):
    report_source = (repo / "Framework" / "report_research.py").read_bytes()

    def run(args, **kwargs):
        requested = args[2].split(":", 1)[0]
        return type("Completed", (), {"stdout": report_source if requested == matching_commit else b"stale"})()

    monkeypatch.setattr(package.subprocess, "run", run)


def test_package_embeds_explicit_report_source_and_rebuilds_deterministically(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    report_source_commit = "abcdef0"
    stub_git_show(monkeypatch, repo, report_source_commit)
    aggregate = tmp_path / "aggregate"
    aggregate.mkdir()
    for extension, count in package.EXPECTED_COUNTS.items():
        for index in range(count):
            (aggregate / f"plot-{index:02d}{extension}").write_bytes(f"{extension}-{index}".encode())

    bundle_dir = tmp_path / "bundle"
    bundle_dir.mkdir()
    expected_review_pdfs = {
        "thesis-draft-review.pdf": b"%PDF-test-thesis",
        "thesis-extract-review.pdf": b"%PDF-test-extract",
    }
    for filename, content in expected_review_pdfs.items():
        (bundle_dir / filename).write_bytes(content)

    archive, first_hash, counts = package.build_bundle(
        repo, aggregate, bundle_dir, report_source_commit,
        delivery_date="2026-12-20",
    )
    assert archive.name == "xai-ids-research-results-2026-12-20.zip"
    assert counts == package.EXPECTED_COUNTS
    suite_receipt_path = package.latest_full_suite_receipt(repo / "docs")
    suite_receipt = suite_receipt_path.read_text()
    expected_suite_result = suite_receipt.split("Result: **", 1)[1].split("**", 1)[0]
    expected_suite_commit = suite_receipt.split("Commit under test: `", 1)[1].split("`", 1)[0]
    with zipfile.ZipFile(archive) as bundle:
        readme = bundle.read("README.txt").decode("utf-8")
        assert "XAI-IDS | Gói kết quả nghiên cứu | 2026-12-20" in readme
        assert f"report_research.py tại mã {report_source_commit}" in readme
        assert "passed, 0 skipped," in expected_suite_result
        assert expected_suite_result in readme
        assert f"on source commit {expected_suite_commit}" in readme
        assert "included suite receipt" in readme
        assert "The full packet suite passed" in readme
        assert "Both PTIT review PDFs are included under review/" in readme
        for filename, content in expected_review_pdfs.items():
            member = f"review/{filename}"
            assert bundle.read(member) == content
        assert f"report/{suite_receipt_path.relative_to(repo / 'docs')}" in bundle.namelist()
        assert "report/results/test-suite-20261220-d66747c.md" in bundle.namelist()
        assert "report/results/test-suite-package-20261220-current-head.md" in bundle.namelist()
        assert "report/results/test-suite-package-20261221-ptit-handoff.md" in bundle.namelist()
        assert "report/results/test-suite-source-archive-20261221.md" in bundle.namelist()
        assert "report/results/e5-stage1-lime-summary-rebuild-20261221.md" in bundle.namelist()
        assert "report/results/markdown-link-audit-20261221.md" in bundle.namelist()
        assert "report/results/iot-prism-v13-preflight-20261221.md" in bundle.namelist()
        assert "report/results/iot-prism-v13-preflight-20261221.json" in bundle.namelist()
        assert "report/results/local-runtime-recheck-20261221.md" in bundle.namelist()
        assert "report/results/colab-status-audit-20261220-reauth.json" in bundle.namelist()
        assert "report/results/test-suite-20261220-e5-five-seed-runner.md" in bundle.namelist()
        assert "report/results/ctu-idseval6-posthoc-xai-20261220.json" in bundle.namelist()
        assert "report/results/ctu-idseval6-posthoc-xai-20261220.md" in bundle.namelist()
        assert "report/ctu-idseval6-posthoc-xai-protocol.md" in bundle.namelist()
        assert "source/scripts/explain_ctu_idseval6_posthoc.py" in bundle.namelist()
        assert "source/tests/test_ctu_posthoc_xai.py" in bundle.namelist()
        assert "source/README.md" in bundle.namelist()
        assert "report/handoff-original-index.md" in bundle.namelist()
        original_docs = {
            "Tai_Lieu_Ban_Giao_XAI_NIDS.docx": "7a59c2f3caeb5738c86e930e492396aa3efbce1e7c665f0b7547fdfda6f9e819",
            "ThachTuanCuong_Decuong.pdf": "57cceb1a2c5137b1209719f18c035603956c76c427ea80db58320b388d55f1a5",
            "TWO_STAGE_PLAN.md": "9780de0e6923a6e8a8018c067036dc5dc817a6c3e9b50c7dab372b66d853a886",
            "XAI-IDS.pdf": "362eeb0cf2127124d1f962e4b19abfb31090b749754894c54a68f200646f8dea",
            "XI2S-IDS.pdf": "1d0286d78ef2673fc9649445aa7a22fa860657cd1bf0d1f0b1d0a839a85b9d27",
        }
        for filename, expected_sha256 in original_docs.items():
            member = f"report/handoff-original/{filename}"
            assert member in bundle.namelist()
            assert hashlib.sha256(bundle.read(member)).hexdigest() == expected_sha256
        assert "report/results/test-suite-20261219-final-verification.md" in bundle.namelist()
        assert "report/results/test-suite-20261219-e6-metadata-correction.md" in bundle.namelist()
        assert "report/results/test-suite-20261219-iomt-protocol-source-audit.md" in bundle.namelist()
        assert "report/iomt-trafficdata-transfer-protocol-v3.md" in bundle.namelist()
        assert "report/iomt-trafficdata-transfer-protocol-v4.md" in bundle.namelist()
        assert "report/results/iomt-trafficdata-transfer-v3-20261219.md" in bundle.namelist()
        assert "report/results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json" in bundle.namelist()
        assert "report/results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json" in bundle.namelist()
        assert "report/results/iomt-trafficdata-stage1-transfer-v4-20261219.json" in bundle.namelist()
        assert "report/results/iomt-trafficdata-stage1-transfer-v4-20261219.md" in bundle.namelist()
        assert "report/results/iomt-trafficdata-stage1-transfer-v4-run-receipt-20261219.json" in bundle.namelist()
        assert "report/results/iomt-trafficdata-protocol-zero-mismatch-20261219.md" in bundle.namelist()
        assert "report/results/iomt-trafficdata-protocol-zero-mismatch-20261219.json" in bundle.namelist()
        assert "report/results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json" in bundle.namelist()
        assert "report/results/e6-stage1-simargl-grouped-vector/metadata-correction-receipt.json" in bundle.namelist()
        assert "source/scripts/correct_e6_simargl_metadata.py" in bundle.namelist()
        assert "source/scripts/audit_iomt_cfm_output_v3.py" in bundle.namelist()
        assert "source/scripts/audit_iomt_protocol_zero_mismatch.py" in bundle.namelist()
        assert "source/tests/test_iomt_protocol_zero_mismatch.py" in bundle.namelist()
        assert "source/scripts/convert_iomt_pcap_ip_to_raw.py" in bundle.namelist()
        assert "source/scripts/IoMTDirectCfmRunner.java" in bundle.namelist()
        assert "source/tests/test_iomt_pcap_raw_conversion.py" in bundle.namelist()
        iomt_audit = json.loads(bundle.read(
            "report/results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json"
        ))
        assert iomt_audit["status"] == "preflight_failed_semantic_mismatch"
        assert iomt_audit["scoring_permitted"] is False
        assert iomt_audit["schema_gate"]["failures"] == [
            "Net Scan.pcap: invalid or zero decoded IP protocol"
        ]
        assert "primary E1 denominator includes 35 SIMARGL2021 grouped-vector runs" in readme
        assert "supplemental CICIDS capture-day audit now has 140/140" in readme
        assert "do not replace the primary 105-run denominator" not in readme
        assert "one deterministic exact scikit-learn KNN result" in readme
        assert "Supplementary IoMT-TrafficData v3 extraction completed on all ten pinned captures" in readme
        assert "no source model was loaded and no target metric is reported" in readme
        assert "Capture 60 had 0 Normal/51 Attack" in readme
        assert "classes were not mixed across captures" in readme
        assert "KNN strict scoring was stopped before completion and is excluded." not in readme
        assert "GeNIS PCAP transfer" in readme
        assert "report/genis-cicids-transfer.md" in bundle.namelist()
        assert "report/results/genis-cicids-transfer-20261217.json" in bundle.namelist()
        assert "report/genis-multicapture-transfer.md" in bundle.namelist()
        assert "report/genis-shift-diagnostic.md" in bundle.namelist()
        assert "report/results/genis-shift-diagnostic-20261217.json" in bundle.namelist()
        assert "report/results/genis-transfer-summary-20261217.csv" in bundle.namelist()
        assert "report/results/genis-transfer-fnr-20261217.svg" in bundle.namelist()
        assert "report/results/genis-cicids-transfer-dos-slowloris-20261217.json" in bundle.namelist()
        assert "report/results/genis-cicids-transfer-dos-udp-20261217.json" in bundle.namelist()
        assert "report/results/test-suite-20261217-genis.md" in bundle.namelist()
        assert "report/results/report-ordering-audit-20261218.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-simargl2022-core.md" in bundle.namelist()
        assert "report/results/test-suite-20261219-tabnet-epoch-resume.md" in bundle.namelist()
        assert "report/cicids-day-baselines.md" in bundle.namelist()
        assert "report/cicids-day-e1-multiseed-progress.md" in bundle.namelist()
        assert "report/results/cicids-day-e1-multiseed-progress-20261219.json" in bundle.namelist()
        assert "report/results/cicids-day-e1-multiseed-progress-20261219/seed44-tuesday-ada.json" in bundle.namelist()
        assert "report/results/cicids-day-e1-multiseed-progress-20261219/seed43-friday-dnn.json" in bundle.namelist()
        assert "report/results/cicids-day-e1-multiseed-complete-20261219.json" in bundle.namelist()
        assert "report/results/cicids-day-e1-multiseed-complete-20261219/seed46-friday-svm.json" in bundle.namelist()
        assert "source/requirements-cicids-day-e1-lock.txt" in bundle.namelist()
        assert "source/scripts/audit_cicids_day_e1_partial.py" in bundle.namelist()
        assert "source/tests/test_audit_cicids_day_e1_partial.py" in bundle.namelist()
        assert "report/e2-matched-budget.md" in bundle.namelist()
        assert "report/e1-e2-run-identity.md" in bundle.namelist()
        assert "source/Framework/tabnet_model.py" in bundle.namelist()
        for source_file in (
            "source/Framework/nsl_core.py",
            "source/Framework/cic_core.py",
            "source/Framework/e5_explain_alerts.py",
            "source/Framework/nsl_csv_transform.py",
            "source/Framework/cic_csv_transform.py",
            "source/scripts/nsl_demo.py",
            "source/requirements-core.txt",
            "source/tests/test_nsl_core.py",
            "source/tests/test_cic_core.py",
            "source/tests/test_e5_explain_alerts.py",
        ):
            assert source_file in bundle.namelist()
        assert "source/Framework/stage2.py" in bundle.namelist()
        assert "source/Framework/e2_budget_matrix.py" in bundle.namelist()
        assert "source/tests/test_tabnet_resume.py" in bundle.namelist()
        assert "source/tests/test_stage2.py" in bundle.namelist()
        assert "source/tests/test_e2_retry.py" in bundle.namelist()
        assert "report/p0-current-rerun.md" in bundle.namelist()
        assert "report/cicids-flowlint-sensitivity.md" in bundle.namelist()
        assert "report/results/cicids-flowlint-audit-20261217.json" in bundle.namelist()
        assert "report/results/cicids-flowlint-sensitivity-20261217.csv" in bundle.namelist()
        assert "report/trustlab-shift-diagnostic.md" in bundle.namelist()
        assert "report/results/trustlab-shift-diagnostic-20261217.json" in bundle.namelist()
        assert "report/results/trustlab-shift-diagnostic-v2-20261217.json" in bundle.namelist()
        assert "report/results/test-suite-20261217-trustlab-frontier.md" in bundle.namelist()
        assert "report/source-snapshots/e6_stage1_simargl_refit-c507af8.py" in bundle.namelist()
        assert "report/core-simargl-reproduce.md" in bundle.namelist()
        assert "report/core-simargl2022-reproduce.md" in bundle.namelist()
        assert "report/core-nsl-reproduce.md" in bundle.namelist()
        assert "report/core-cicids-reproduce.md" in bundle.namelist()
        assert "report/demo-nsl-runbook.md" in bundle.namelist()
        assert "report/results/core-nsl-cli-post-audit-20261219.json" in bundle.namelist()
        assert "report/results/core-nsl-final-source-zip-e2e-20261222.json" in bundle.namelist()
        assert "report/results/core-three-benchmark-final-source-zip-e2e-20261222.json" in bundle.namelist()
        assert "report/results/core-cicids-cli-post-audit-20261219.json" in bundle.namelist()
        assert "report/results/core-simargl-cli-post-audit-20261219.json" in bundle.namelist()
        cli_receipt = json.loads(bundle.read("report/results/core-nsl-cli-post-audit-20261219.json"))
        assert cli_receipt["status"] == "passed"
        assert cli_receipt["results"]["mixed"]["counts"]["alerts"] == 2
        assert cli_receipt["results"]["clear"]["timings_ms"]["stage2_ms"] == 0
        final_zip_receipt = json.loads(bundle.read("report/results/core-nsl-final-source-zip-e2e-20261222.json"))
        assert final_zip_receipt["status"] == "passed"
        assert final_zip_receipt["results"]["mixed"]["alerts"] == 2
        assert final_zip_receipt["results"]["mixed"]["explained"] == 2
        assert final_zip_receipt["results"]["clear"]["stage2_ms"] == 0
        three_benchmark_receipt = json.loads(
            bundle.read("report/results/core-three-benchmark-final-source-zip-e2e-20261222.json")
        )
        assert three_benchmark_receipt["status"] == "passed"
        assert three_benchmark_receipt["source"]["commit"] == "3c00c34"
        assert three_benchmark_receipt["inputs"]["labels_used_to_select_demo_paths"] is False
        assert "label columns were removed" in three_benchmark_receipt["inputs"]["nsl"]["note"]
        for dataset in ("nsl", "cicids", "simargl"):
            assert three_benchmark_receipt["results"][dataset]["mixed"]["counts"]["alerts"] == 2
            assert three_benchmark_receipt["results"][dataset]["mixed"]["counts"]["explained"] == 2
            assert three_benchmark_receipt["results"][dataset]["clear"]["counts"]["alerts"] == 0
            assert three_benchmark_receipt["results"][dataset]["clear"]["counts"]["explained"] == 0
        cic_cli_receipt = json.loads(bundle.read("report/results/core-cicids-cli-post-audit-20261219.json"))
        assert cic_cli_receipt["status"] == "passed"
        assert cic_cli_receipt["results"]["mixed"]["counts"]["alerts"] == 2
        assert cic_cli_receipt["results"]["clear"]["timings_ms"]["stage2_ms"] == 0
        simargl_cli_receipt = json.loads(bundle.read("report/results/core-simargl-cli-post-audit-20261219.json"))
        assert simargl_cli_receipt["status"] == "passed"
        assert simargl_cli_receipt["inputs"]["labels_read"] is False
        assert simargl_cli_receipt["results"]["mixed"]["counts"]["alerts"] == 2
        assert simargl_cli_receipt["results"]["clear"]["counts"]["alerts"] == 0
        assert "report/results/simargl2022-core-alert-seed42.json" in bundle.namelist()
        assert "report/results/simargl2022-core-portability-20261218.json" in bundle.namelist()
        assert "report/results/simargl2022-sensor-inventory.json" in bundle.namelist()
        assert "report/simargl-cross-version-transfer.md" in bundle.namelist()
        assert "report/simargl-cross-version-transfer-protocol.md" in bundle.namelist()
        assert "report/results/simargl-cross-version-transfer-20261219.json" in bundle.namelist()
        assert "source/Framework/simargl_cross_version_transfer.py" in bundle.namelist()
        assert "source/tests/test_simargl_cross_version_transfer.py" in bundle.namelist()
        transfer = json.loads(bundle.read("report/results/simargl-cross-version-transfer-20261219.json"))
        assert transfer["evaluation"]["source_row_weighted"]["rows"] == 30_148_258
        assert transfer["evaluation"]["source_row_weighted"]["fn"] == 6_425_793
        assert "posthoc" in transfer["protocol"]
        assert "not confirmatory" in readme
        assert "source/Framework/simargl2022_core.py" in bundle.namelist()
        assert "source/tests/test_simargl2022_core.py" in bundle.namelist()
        assert "report/results/simargl-core-public-seed42-receipt.json" in bundle.namelist()
        assert "report/results/simargl-core-portability-reaudit-20261217.json" in bundle.namelist()
        assert "report/cic-ton-transfer-full.md" in bundle.namelist()
        assert "report/results/cic-ton-transfer-uq-v4-20261217.json" in bundle.namelist()
        assert "report/results/p0-current-v2/per-seed-classes.csv" in bundle.namelist()
        assert "report/simargl-public-grouped-vector.md" in bundle.namelist()
        assert "report/simargl-public-part2-holdout.md" in bundle.namelist()
        assert "report/results/e1-simargl2021-part2-holdout-20261218.json" in bundle.namelist()
        assert "source/RoEduNet-SIMARGL2021/public_part2_holdout.py" in bundle.namelist()
        assert "source/tests/test_simargl_part2_holdout.py" in bundle.namelist()
        assert "source-row-weighted FNR was 46.6280%" in readme
        assert "not five independent holdouts" in readme
        assert "report/results/e1-simargl2021-grouped-vector/summary.csv" in bundle.namelist()
        assert "report/results/e1-simargl2021-grouped-vector/verification-receipt.json" in bundle.namelist()
        assert "report/results/e1-simargl2021-grouped-vector/simargl2021/dnn/seed42.json" in bundle.namelist()
        assert "report/results/e1-simargl2021-grouped-vector/simargl2021/svm/seed46.log" in bundle.namelist()
        assert "report/results/e1-simargl2021-grouped-vector/runtimes/t4-smoke/seed42.json" in bundle.namelist()
        assert "report/e6-genis-packetization-pilot.md" in bundle.namelist()
        assert "report/e6-genis-packetization-multiflow.md" in bundle.namelist()
        assert "report/e6-genis-packetization-corrected.md" in bundle.namelist()
        assert "report/results/e6-genis-packetization-multiflow-corrected-20261218.json" in bundle.namelist()
        assert "report/results/e6-genis-packetization-tree-shap-anchors-corrected-20261218.json" in bundle.namelist()
        assert "report/results/e6-genis-packetization-paired-tree-shap-stability-corrected-20261218.json" in bundle.namelist()
        assert "source/tests/test_e6_packetization.py" in bundle.namelist()
        assert "report/results/e6-genis-packetization-multiflow-20261217.json" in bundle.namelist()
        assert "report/e6-genis-packetization-noop-control.md" in bundle.namelist()
        assert "report/results/e6-genis-packetization-noop-control-20261218.json" in bundle.namelist()
        assert "report/results/e6-genis-packetization-sample-20261217.json" in bundle.namelist()
        assert "report/e6-iot23-capture48-packetization-protocol.md" in bundle.namelist()
        assert "report/e6-iot23-capture7-packetization-protocol.md" in bundle.namelist()
        assert "report/e6-iot23-capture60-packetization-protocol.md" in bundle.namelist()
        assert "report/e6-iot23-capture60-packetization-protocol-v2.md" in bundle.namelist()
        assert "report/results/e6-iot23-capture48-preflight-20261218.json" in bundle.namelist()
        assert "report/results/e6-iot23-capture7-preflight-20261218.json" in bundle.namelist()
        assert "report/results/e6-iot23-capture60-preflight-20261218.json" in bundle.namelist()
        assert "report/results/e6-iot23-capture60-preflight-20261218.md" in bundle.namelist()
        assert "report/results/e6-iot23-capture34-preflight-20261219.json" in bundle.namelist()
        assert "report/results/e6-iot23-capture34-preflight-20261219.md" in bundle.namelist()
        assert "report/e6-iot23-capture3-packetization.md" in bundle.namelist()
        assert "report/results/e6-iot23-capture3-packetization-preflight-20261219.json" in bundle.namelist()
        assert "report/results/e6-iot23-capture3-packetization-20261219.json" in bundle.namelist()
        assert "report/results/e6-iot23-capture3-tree-shap-stability-20261219.json" in bundle.namelist()
        tree_shap = json.loads(bundle.read(
            "report/results/e6-iot23-capture3-tree-shap-stability-20261219.json"
        ))
        assert "per_case" not in tree_shap
        assert tree_shap["mean_sd_across_five_model_seeds"]["mean_top5_jaccard"]["mean"] == pytest.approx(0.7969924812030075)
        assert tree_shap["by_decision_change"]["decision_changed"]["maximum_minimum_probability_distance_to_threshold"] == pytest.approx(0.0006293916801034601)
        assert tree_shap["decision_transitions_by_label"]["Attack"]["Alert_to_Normal"] == 9
        assert tree_shap["decision_transitions_by_label"]["Attack"]["Normal_to_Alert"] == 2
        assert tree_shap["decision_transitions_by_label"]["Normal"]["Alert_to_Normal"] == 8
        assert tree_shap["decision_transitions_by_label"]["Normal"]["Normal_to_Alert"] == 5
        assert "38 label-window-matched pairs" in readme
        assert "Paired TreeSHAP top-5 Jaccard was 0.797 ± 0.027 SD" in readme
        assert "all decision flips had a probability within 0.000629" in readme
        assert "source/scripts/explain_e6_iot23_packetization.py" in bundle.namelist()
        assert "source/tests/test_e6_iot23_packetization_explanations.py" in bundle.namelist()
        assert "report/results/test-suite-20261219-iot23-capture3.md" in bundle.namelist()
        assert "report/results/test-suite-20261219-iot23-capture3-shap.md" in bundle.namelist()
        assert "report/results/test-suite-20261219-core-cli-audit.md" in bundle.namelist()
        assert "report/results/test-suite-20261219-iot23-det-label.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-capture60-package.md" in bundle.namelist()
        assert "source/Framework/e6_iot23_classic_pcap.py" in bundle.namelist()
        assert "report/e6-cyberflow-external-transfer.md" in bundle.namelist()
        assert "report/results/e6-cyberflow-cfm-join-20261217.json" in bundle.namelist()
        assert "report/results/e6-cyberflow-stage1-transfer-20261217.json" in bundle.namelist()
        assert "report/results/test-suite-20261217-cyberflow.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-post-strict-forward.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-main-sync.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-package-fix.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-knn-supplement.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-packet-image.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-report-audit.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-final-audit.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-scenario-holdout.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-iot23-capture34.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-iot23-capture8.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-iot23-v2-capture21.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-e6-noop-control.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-e6-padding-fix.md" in bundle.namelist()
        assert "report/results/iot23-ctu34-e1-15feature-join-20261218.json" in bundle.namelist()
        assert "report/results/iot23-ctu34-e1-15feature-transfer-20261218.json" in bundle.namelist()
        assert "report/results/iot23-ctu8-e1-15feature-join-20261218.json" in bundle.namelist()
        assert "report/results/iot23-ctu8-e1-15feature-transfer-20261218.json" in bundle.namelist()
        assert "report/iot23-v2-capture-transfer-protocol.md" in bundle.namelist()
        assert "report/results/iot23-v2-capture21-transfer-20261218.md" in bundle.namelist()
        assert "report/results/iot23-v2-capture21-join-20261218.json" in bundle.namelist()
        assert "report/results/iot23-v2-capture21-transfer-20261218.json" in bundle.namelist()
        assert "report/results/report-generator-audit-20261218.md" in bundle.namelist()
        assert "report/e6-real-neighbors.md" in bundle.namelist()
        assert "report/e6-cross-stage-summary.md" in bundle.namelist()
        assert "report/e6-simargl-public-stage1.md" in bundle.namelist()
        assert "report/e3-matched-fpr.md" in bundle.namelist()
        assert "report/e3-matched-results.md" in bundle.namelist()
        assert "report/e3-native-vs-matched.md" in bundle.namelist()
        assert "source/Dockerfile.local" in bundle.namelist()
        assert "source/.dockerignore" in bundle.namelist()
        assert "source/Framework/iot23_e1_checkpoint_transfer.py" in bundle.namelist()
        assert "source/Framework/e3_prepare.py" in bundle.namelist()
        assert "source/tests/test_e3_prepare.py" in bundle.namelist()
        assert "source/CICIDS-2017/cicids_preprocessing.py" in bundle.namelist()
        assert "source/scripts/audit_iot23_cfm_join.py" in bundle.namelist()
        assert "source/scripts/audit_e6_genis_packetization_noop.py" in bundle.namelist()
        assert "source/scripts/create_e6_genis_packetization_noop_control.py" in bundle.namelist()
        assert "source/tests/test_e6_packetization_noop_audit.py" in bundle.namelist()
        assert "source/tests/test_iot23_e1_checkpoint_transfer.py" in bundle.namelist()
        assert "source/scripts/local.sh" in bundle.namelist()
        assert "report/results/e1-simargl2021-strict-forward/knn-exact.json" in bundle.namelist()
        assert "report/results/e1-simargl2021-strict-forward/knn-exact-receipt.json" in bundle.namelist()
        assert "report/results/e1-simargl2021-strict-forward/knn-gpu-preflight.json" in bundle.namelist()
        assert "report/results/test-suite-20261218-final-delivery.md" in bundle.namelist()
        assert "report/results/run-study-plan-20261218.md" in bundle.namelist()
        assert "report/results/test-suite-20261218-grouped-p0.md" in bundle.namelist()
        assert "report/results/p0-simargl2021-grouped-v1/summary.csv" in bundle.namelist()
        assert "report/results/p0-simargl2021-grouped-v1/classes.csv" in bundle.namelist()
        assert "report/results/p0-simargl2021-grouped-v1/per-seed.csv" in bundle.namelist()
        assert "report/results/p0-simargl2021-grouped-v1/per-seed-classes.csv" in bundle.namelist()
        assert "report/results/p0-simargl2021-grouped-v1/confusion-matrices.csv" in bundle.namelist()
        assert "report/results/p0-simargl2021-grouped-v1/verification-receipt.json" in bundle.namelist()
        assert "source/scripts/audit_cyberflow_cfm_join.py" in bundle.namelist()
        assert "source/scripts/score_cyberflow_stage1_transfer.py" in bundle.namelist()
        assert "source/scripts/verify_simargl_grouped_e1.py" in bundle.namelist()
        assert "source/scripts/colab_simargl_strict_knn_sklearn.py" in bundle.namelist()
        assert "source/scripts/verify_simargl_strict_knn.py" in bundle.namelist()
        assert "source/tests/test_verify_simargl_strict_knn.py" in bundle.namelist()
        assert "source/tests/test_simargl_grouped_e1_verifier.py" in bundle.namelist()
        assert "source/tests/test_cyberflow_cfm_join.py" in bundle.namelist()
        assert "source/tests/test_cyberflow_stage1_transfer.py" in bundle.namelist()
        assert "source/scripts/audit_ciciomt2024_pcap_test.py" in bundle.namelist()
        assert "source/tests/test_audit_ciciomt2024_pcap_test.py" in bundle.namelist()
        assert "source/scripts/run_study.py" in bundle.namelist()
        assert "source/tests/test_run_study_plan.py" in bundle.namelist()
        assert "report/data-provenance-and-holdout.md" in bundle.namelist()
        assert "source/scripts/select_e6_genis_packetization_sample.py" in bundle.namelist()
        assert "source/scripts/prepare_e6_genis_packetization_sample.py" in bundle.namelist()
        assert "source/scripts/score_e6_genis_packetization_sample.py" in bundle.namelist()
        assert bundle.testzip() is None
        for line in bundle.read("MANIFEST.sha256").decode().splitlines():
            expected, name = line.split("  ", 1)
            assert hashlib.sha256(bundle.read(name)).hexdigest() == expected

    extract_pdf = bundle_dir / "thesis-extract-review.pdf"
    extract_content = extract_pdf.read_bytes()
    extract_pdf.unlink()
    with pytest.raises(ValueError, match="Both PTIT review PDFs"):
        package.build_bundle(
            repo, aggregate, bundle_dir, report_source_commit,
            delivery_date="2026-12-20",
        )
    extract_pdf.write_bytes(extract_content)

    _, second_hash, _ = package.build_bundle(
        repo, aggregate, bundle_dir, report_source_commit,
        delivery_date="2026-12-20",
    )
    assert first_hash == second_hash

    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        package.build_bundle(
            repo, aggregate, bundle_dir, report_source_commit,
            delivery_date="20261220",
        )


def test_package_rejects_stale_report_source_commit(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    stub_git_show(monkeypatch, repo)
    with pytest.raises(ValueError, match="does not match"):
        package.build_bundle(repo, tmp_path / "missing", tmp_path / "bundle", "9acd94c")


def test_package_cli_requires_report_source_commit(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["package_research_results.py"])
    with pytest.raises(SystemExit) as error:
        package.main()
    assert error.value.code == 2


def test_package_cli_defaults_to_full_verified_aggregate(tmp_path, monkeypatch):
    captured = {}

    def fake_build_bundle(repo, aggregate_dir, out_dir, report_source_commit, delivery_date):
        captured["aggregate_dir"] = aggregate_dir
        captured["report_source_commit"] = report_source_commit
        captured["delivery_date"] = delivery_date
        return tmp_path / "bundle.zip", "abc123", package.EXPECTED_COUNTS

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(package, "build_bundle", fake_build_bundle)
    monkeypatch.setattr(
        sys,
        "argv",
        ["package_research_results.py", "--report-source-commit", "abcdef0"],
    )

    package.main()

    assert captured["aggregate_dir"] == package.DEFAULT_AGGREGATE_DIR
    assert captured["report_source_commit"] == "abcdef0"
    assert captured["delivery_date"] == "2026-12-19"
