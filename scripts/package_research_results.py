#!/usr/bin/env python3
"""Create a checksummed, aggregate-only XAI-IDS research results bundle."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
from pathlib import Path
import re
import subprocess
import zipfile


REVIEW_PDF_FILES = (
    "thesis-draft-review.pdf",
    "thesis-extract-review.pdf",
)


REPORT_FILES = (
    "HANDOFF.md",
    "final-research-report.md",
    "thesis-draft.md",
    "thesis-extract.md",
    "source-literature-audit.md",
    "handoff-original-index.md",
    "handoff-original/Tai_Lieu_Ban_Giao_XAI_NIDS.docx",
    "handoff-original/ThachTuanCuong_Decuong.pdf",
    "handoff-original/TWO_STAGE_PLAN.md",
    "handoff-original/XAI-IDS.pdf",
    "handoff-original/XI2S-IDS.pdf",
    "rq5-feature-reference.md",
    "results/rq5-table10-12-feature-overlap.csv",
    "results/rq5-table10-12-feature-overlap.json",
    "research-results-synthesis.md",
    "e1-cic-uncapped.md",
    "cicids-flowlint-sensitivity.md",
    "p0-current-rerun.md",
    "acceptance-checklist.md",
    "local-research-checklist.md",
    "project-status.md",
    "completion-audit.md",
    "e1-e2-run-identity.md",
    "e3-matched-fpr.md",
    "e3-matched-results.md",
    "e3-native-vs-matched.md",
    "e2-matched-budget.md",
    "results/e6-cicids-pcap-reproduction-pilot.md",
    "results/e6-cicids-pcap-reproduction.json",
    "results/e6-iot23-preflight-20261217.md",
    "e6-iot23-capture48-packetization-protocol.md",
    "e6-iot23-capture7-packetization-protocol.md",
    "e6-iot23-capture60-packetization-protocol.md",
    "e6-iot23-capture60-packetization-protocol-v2.md",
    "results/e6-iot23-capture48-preflight-20261218.md",
    "results/e6-iot23-capture48-preflight-20261218.json",
    "results/e6-iot23-capture7-preflight-20261218.md",
    "results/e6-iot23-capture7-preflight-20261218.json",
    "results/e6-iot23-capture60-preflight-20261218.md",
    "results/e6-iot23-capture60-preflight-20261218.json",
    "results/e6-iot23-capture34-preflight-20261219.md",
    "results/e6-iot23-capture34-preflight-20261219.json",
    "e6-iot23-capture3-packetization.md",
    "results/e6-iot23-capture3-packetization-preflight-20261219.json",
    "results/e6-iot23-capture3-packetization-20261219.json",
    "results/e6-iot23-capture3-tree-shap-stability-20261219.json",
    "results/test-suite-20261219-iot23-capture3.md",
    "results/test-suite-20261219-iot23-capture3-shap.md",
    "results/test-suite-20261219-core-cli-audit.md",
    "results/test-suite-20261219-final-verification.md",
    "results/test-suite-20261219-simargl-plan-fix.md",
    "results/test-suite-20261219-e6-metadata-correction.md",
    "results/test-suite-20261219-iomt-protocol-source-audit.md",
    "results/test-suite-20261219-iot23-det-label.md",
    "results/test-suite-20261219-cicids2018-two-stage.md",
    "results/test-suite-20261219-simargl-cross-version.md",
    "results/test-suite-20261220-current-head.md",
    "results/test-suite-package-20261221-ptit-handoff.md",
    "results/test-suite-source-archive-20261221.md",
    "results/e5-stage1-lime-summary-rebuild-20261221.md",
    "results/markdown-link-audit-20261221.md",
    "results/iot-prism-v13-preflight-20261221.md",
    "results/iot-prism-v13-preflight-20261221.json",
    "results/local-runtime-recheck-20261221.md",
    "results/test-suite-20261221-current-head.md",
    "results/github-actions-local-only-recheck-20261221.md",
    "results/thesis-export-20261221.md",
    "results/test-suite-20261220-d66747c.md",
    "results/test-suite-package-20261220-current-head.md",
    "results/colab-status-audit-20261220.json",
    "results/colab-status-audit-20261220-reauth.json",
    "results/colab-status-audit-20261221.json",
    "results/colab-status-audit-20261221-reauth.json",
    "results/local-pcap-recheck-20261221.json",
    "results/test-suite-20261220-e5-five-seed-runner.md",
    "e6-medbiot-mirai-lock-transfer.md",
    "medbiot-mirai-lock-transfer-protocol-20261220.md",
    "medbiot-mirai-lock-transfer-protocol-amendment-20261220.md",
    "results/e6-medbiot-mirai-lock-preflight-20261220.json",
    "results/e6-medbiot-mirai-lock-transfer-20261220.json",
    "results/e6-medbiot-mirai-lock-shift-20261220.json",
    "results/test-suite-20261218-capture60-package.md",
    "source-snapshots/select_e6_iot23_packetization_candidates-pre-capture7-schema-fix.py",
    "results/iot23-ctu34-pcap-join-20261217.json",
    "results/iot23-ctu8-pcap-join-20261217.json",
    "results/iot23-ctu8-transfer-20261217.json",
    "results/iot23-ctu8-diagnostic-20261217.json",
    "results/iot23-ctu8-e1-15feature-join-20261218.json",
    "results/iot23-ctu8-e1-15feature-transfer-20261218.json",
    "iot23-v2-capture-transfer-protocol.md",
    "results/iot23-v2-capture21-transfer-20261218.md",
    "results/iot23-v2-capture21-join-20261218.json",
    "results/iot23-v2-capture21-transfer-20261218.json",
    "results/iot23-ctu34-transfer-20261218.json",
    "results/iot23-ctu34-diagnostic-20261218.json",
    "results/iot23-ctu34-e1-15feature-join-20261218.json",
    "results/iot23-ctu34-e1-15feature-transfer-20261218.json",
    "genis-cicids-transfer.md",
    "genis-multicapture-transfer.md",
    "results/genis-e1-15-transfer-20261217.json",
    "genis-shift-diagnostic.md",
    "results/genis-transfer-summary-20261217.csv",
    "results/genis-transfer-fnr-20261217.svg",
    "results/genis-cicids-transfer-20261217.json",
    "results/genis-cicids-transfer-bruteforce-smb-20261217.json",
    "results/genis-cicids-transfer-bruteforce-ssh-20261217.json",
    "results/genis-cicids-transfer-bruteforce-ssh-ftp-20261217.json",
    "results/genis-cicids-transfer-dos-slowloris-20261217.json",
    "results/genis-cicids-transfer-dos-udp-20261217.json",
    "results/genis-shift-diagnostic-20261217.json",
    "core-simargl-reproduce.md",
    "core-simargl2022-reproduce.md",
    "results/simargl2022-sensor-inventory.json",
    "simargl-cross-version-transfer.md",
    "simargl-cross-version-transfer-protocol.md",
    "results/simargl-cross-version-transfer-20261219.json",
    "results/simargl2022-core-alert-seed42.json",
    "results/simargl2022-core-portability-20261218.json",
    "results/core-nsl-handoff-rerun-20261217.json",
    "results/core-nsl-cli-post-audit-20261219.json",
    "results/core-three-benchmark-source-zip-e2e-20261221.json",
    "results/core-cicids-cli-post-audit-20261219.json",
    "results/core-simargl-cli-post-audit-20261219.json",
    "core-nsl-reproduce.md",
    "core-cicids-reproduce.md",
    "demo-nsl-runbook.md",
    "results/simargl-core-public-seed42.json",
    "results/simargl-core-public-seed42-receipt.json",
    "results/simargl-core-portability-reaudit-20261217.json",
    "results/e6-structural-perturbation-preflight-20261216.md",
    "e6-deletion-ablation.md",
    "results/e6-stage1-real-neighbors-nsl.json",
    "results/e6-stage1-real-neighbors-cicids.json",
    "results/e6-stage1-real-neighbors-simargl-public.json",
    "results/e6-nsl-real-neighbors-30-per-class-multiseed.json",
    "results/e6-cicids-real-neighbors-30-per-class-multiseed.json",
    "e6-controlled-packet-testbench.md",
    "results/e6-packet-testbed-20261216.json",
    "experiment-plan.md",
    "data-provenance-and-holdout.md",
    "results/ciciomt-kaggle-schema-preflight-20261219.md",
    "results/ciciomt-kaggle-test-feature-recheck-20261221.md",
    "results/ciciot2023-access-recheck-20261221.md",
    "results/ciciot2023-access-recheck-20261221.json",
    "results/cicddos2019-access-audit-20261221.md",
    "results/cicddos2019-access-audit-20261221.json",
    "cic-ddos2019-transfer-protocol.md",
    "results/cicddos2019-transfer-access-recheck-20261221.md",
    "results/cicddos2019-transfer-access-recheck-20261221.json",
    "results/test-suite-20261221-a6226b0.md",
    "results/ciciomt2024-form-recheck-20261221.md",
    "iomt-trafficdata-transfer-protocol.md",
    "iomt-trafficdata-transfer-protocol-v2.md",
    "iomt-trafficdata-transfer-protocol-v3.md",
    "iomt-trafficdata-transfer-protocol-v4.md",
    "results/iomt-trafficdata-preflight-20261219.md",
    "results/iomt-trafficdata-cfm-extraction-audit-20261219.json",
    "results/iomt-trafficdata-transfer-v3-20261219.md",
    "results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json",
    "results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json",
    "results/iomt-trafficdata-stage1-transfer-v4-20261219.json",
    "results/iomt-trafficdata-stage1-transfer-v4-20261219.md",
    "results/iomt-trafficdata-stage1-transfer-v4-run-receipt-20261219.json",
    "results/iomt-trafficdata-protocol-zero-mismatch-20261219.md",
    "results/iomt-trafficdata-protocol-zero-mismatch-20261219.json",
    "results/iomt-trafficdata-source-manifest.json",
    "local-runtime.md",
    "results/test-suite-20261216-cross-source-report.md",
    "results/test-suite-20261216-package-rebuild.md",
    "results/test-suite-20261216-class-id-audit.md",
    "results/test-suite-20261216-cic-unsw-transfer.md",
    "results/test-suite-20261216-trustlab-transfer.md",
    "results/test-suite-20261216-packet-testbed.md",
    "results/test-suite-20261216-e6-deletion.md",
    "results/test-suite-20261217-cic-ton-transfer.md",
    "results/test-suite-20261217-cicids-flowlint.md",
    "results/test-suite-20261217-trustlab-shift.md",
    "results/test-suite-20261217-trustlab-frontier.md",
    "results/test-suite-20261217-iot23-audit.md",
    "results/test-suite-20261217-run-study-orchestration.md",
    "source-snapshots/e6_stage1_simargl_refit-c507af8.py",
    "source-snapshots/tabnet_model-2ae7adc.py",
    "source-snapshots/e5_explain_alerts-17bd38b.py",
    "source-snapshots/e6_stage1_real_neighbors-grouped-e5-f5b1a36b.py",
    "results/cicids-flowlint-audit-20261217.json",
    "results/cicids-flowlint-labels-v4-20261217.txt",
    "results/cicids-flowlint-sensitivity-20261217.csv",
    "results/cicids-flowlint-sensitivity-20261217.json",
    "results/cicids-flowlint-v4-20261217.json",
    "results/p0-current-v2/summary.csv",
    "results/p0-current-v2/classes.csv",
    "results/p0-current-v2/per-seed.csv",
    "results/p0-current-v2/per-seed-classes.csv",
    "results/p0-current-v2/confusion-matrices.csv",
    "results/p0-current-v2/provenance.json",
    "results/p0-current-v2/figures/macro-f1-test.png",
    "results/p0-current-v2/figures/confusion-test-nsl-kdd.png",
    "results/p0-current-v2/figures/confusion-test-cicids-2017.png",
    "results/p0-current-v2/figures/confusion-test-simargl2021.png",
    "results/external-transfer-preflight-20261216.md",
    "trustlab-transfer-full.md",
    "trustlab-shift-diagnostic.md",
    "cicids-trustlab-transfer-protocol.md",
    "results/trustlab-dataset-preflight-20261216.json",
    "results/trustlab-transfer-20261216.json",
    "results/trustlab-shift-diagnostic-20261217.json",
    "results/trustlab-shift-diagnostic-v2-20261217.json",
    "results/cic-ton-transfer-preflight-20261216.md",
    "results/cic-ton-transfer-preflight-20261216.json",
    "cic-ton-transfer-full.md",
    "results/cic-ton-transfer-uq-v4-20261217.json",
    "cic-unsw-transfer-full.md",
    "results/cic-unsw-transfer-20261216.json",
    "results/cic-unsw-transfer-preflight-20261216.json",
    "e6-genis-packetization-pilot.md",
    "results/e6-genis-packetization-20261217.json",
    "e6-genis-packetization-multiflow.md",
    "results/e6-genis-packetization-multiflow-20261217.json",
    "e6-genis-packetization-noop-control.md",
    "results/e6-genis-packetization-noop-control-20261218.json",
    "e6-genis-packetization-corrected.md",
    "results/e6-genis-packetization-multiflow-corrected-20261218.json",
    "results/e6-genis-packetization-tree-shap-anchors-corrected-20261218.json",
    "results/e6-genis-packetization-paired-tree-shap-stability-corrected-20261218.json",
    "e6-genis-packetization-xai.md",
    "results/e6-genis-packetization-tree-shap-anchors-20261217.json",
    "results/e6-genis-packetization-paired-tree-shap-stability-20261218.json",
    "results/e6-genis-packetization-sample-20261217.json",
    "e6-cyberflow-external-transfer.md",
    "cyberflow-cross-capture-protocol-20261219.md",
    "e6-cyberflow-cross-capture-followup.md",
    "cyberflow-third-session-transfer-protocol-20261220.md",
    "e6-cyberflow-third-session-followup.md",
    "results/e6-cyberflow-cfm-join-20261217.json",
    "results/e6-cyberflow-stage1-transfer-20261217.json",
    "results/e6-cyberflow-cfm-join-20261219.json",
    "results/e6-cyberflow-stage1-transfer-20261219.json",
    "results/e6-cyberflow-third-session-join-20261220.json",
    "results/e6-cyberflow-third-session-transfer-20261220.json",
    "results/test-suite-20261217-cyberflow.md",
    "results/test-suite-20261218-post-strict-forward.md",
    "results/test-suite-20261218-final-delivery.md",
    "results/test-suite-20261218-grouped-e5e6.md",
    "results/test-suite-20261218-main-sync.md",
    "results/test-suite-20261218-package-fix.md",
    "results/test-suite-20261218-knn-supplement.md",
    "results/test-suite-20261218-packet-image.md",
    "results/test-suite-20261218-report-audit.md",
    "results/test-suite-20261218-final-audit.md",
    "results/test-suite-20261218-scenario-holdout.md",
    "results/test-suite-20261218-iot23-capture34.md",
    "results/test-suite-20261218-iot23-capture8.md",
    "results/test-suite-20261218-iot23-v2-capture21.md",
    "results/test-suite-20261218-e6-noop-control.md",
    "results/test-suite-20261218-e6-padding-fix.md",
    "results/test-suite-20261218-iot23-packetization-preflight.md",
    "results/test-suite-20261218-report-ordering.md",
    "results/test-suite-20261218-simargl2022-core.md",
    "results/report-ordering-audit-20261218.md",
    "results/report-generator-audit-20261218.md",
    "e6-real-neighbors.md",
    "e6-cross-stage-summary.md",
    "e6-simargl-public-stage1.md",
    "results/run-study-plan-20261218.md",
    "results/test-suite-20261218-grouped-p0.md",
    "results/test-suite-20261219-tabnet-epoch-resume.md",
    "results/p0-simargl2021-grouped-v1/summary.csv",
    "results/p0-simargl2021-grouped-v1/classes.csv",
    "results/p0-simargl2021-grouped-v1/per-seed.csv",
    "results/p0-simargl2021-grouped-v1/per-seed-classes.csv",
    "results/p0-simargl2021-grouped-v1/confusion-matrices.csv",
    "results/p0-simargl2021-grouped-v1/manifest.json",
    "results/p0-simargl2021-grouped-v1/verification-receipt.json",
)
REPORT_FILES += (
    "results/test-suite-20261220-cupid-final.md",
    "cupid-human-transfer-protocol-20261220.md",
    "cupid-human-stage1-transfer-20261220.md",
    "results/cupid-human-preflight-20261220.json",
    "results/cupid-human-stage1-transfer-20261220.json",
    "ctu-idseval6-stage1-transfer.md",
    "ctu-idseval6-transfer-protocol.md",
    "ctu-idseval6-transfer-protocol-amendment.md",
    "ctu-idseval6-transfer-protocol-amendment-2.md",
    "ctu-idseval6-posthoc-xai-protocol.md",
    "results/ctu-idseval6-posthoc-xai-20261220.md",
    "results/ctu-idseval6-posthoc-xai-20261220.json",
    "results/ctu-idseval6-join-preflight-20261219.json",
    "results/ctu-idseval6-stage1-transfer-20261219.json",
    "results/ctu-idseval6-seed-metrics-20261219.csv",
    "results/ctu-idseval6-per-capture-seed-20261219.csv",
    "results/ctu-idseval6-capture-coverage-20261219.csv",
    "results/ctu-idseval6-per-capture-fnr-20261219.png",
)
GROUPED_SIMARGL_MODELS = ("lgbm", "rf", "ada", "knn", "mlp", "dnn", "svm")
GROUPED_SIMARGL_RUN_FILES = tuple(
    f"results/e1-simargl2021-grouped-vector/simargl2021/{model}/seed{seed}.{suffix}"
    for model in GROUPED_SIMARGL_MODELS
    for seed in (42, 43, 44, 45, 46)
    for suffix in ("json", "log")
)
STRICT_SIMARGL_MODELS = ("lgbm", "rf", "ada", "mlp", "dnn", "svm")
STRICT_SIMARGL_RUN_FILES = tuple(
    f"results/e1-simargl2021-strict-forward/simargl2021/{model}/seed{seed}.{suffix}"
    for model in STRICT_SIMARGL_MODELS
    for seed in (42, 43, 44, 45, 46)
    for suffix in ("json", "log")
)
REPORT_FILES += (
    "simargl-public-grouped-vector.md",
    "simargl-public-scenario-holdout.md",
    "simargl-public-part2-holdout.md",
    "results/e1-simargl2021-part2-holdout-20261218.json",
    "results/e1-simargl2021-scenario-holdout/manifest.json",
    "results/e1-simargl2021-scenario-holdout/result.json",
    "results/e1-simargl2021-scenario-holdout/verification-receipt.json",
    *(f"results/e1-simargl2021-scenario-holdout/seed{seed}.json" for seed in (42, 43, 44, 45, 46)),
    "e5-simargl-public-grouped-vector.md",
    "e6-simargl-grouped-vector-stage1.md",
    "e5-stage1-lime-full-census.md",
    "results/e1-simargl2021-grouped-vector/runs.csv",
    "results/e5-stage1-lime/simargl2021-grouped-vector/summary.json",
    "results/e5-stage1-lime/simargl2021-grouped-vector/manifest.json",
    "results/e5-stage1-lime/simargl2021-grouped-vector/seed-receipts.json",
    "results/e5-stage1-lime/simargl2021-grouped-vector/artifact-receipt.json",
    "results/e5-stage1-lime/lime-r2-latency.png",
    "results/e5-stage1-lime/lime-r2-latency.svg",
    "results/e6-stage1-simargl-grouped-vector/result.json",
    "results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json",
    "results/e6-stage1-simargl-grouped-vector/metadata-correction-receipt.json",
    "results/e6-stage1-simargl-grouped-vector/refit-manifest.json",
    "results/e6-stage1-simargl-grouped-vector/seed42-refit-receipt.json",
    "results/e6-stage1-simargl-grouped-vector/seed43-refit-receipt.json",
    "results/e6-stage1-simargl-grouped-vector/seed44-refit-receipt.json",
    "results/e6-stage1-simargl-grouped-vector/seed45-refit-receipt.json",
    "results/e6-stage1-simargl-grouped-vector/seed46-refit-receipt.json",
    "results/e6-stage1-simargl-grouped-vector/artifact-receipt.json",
    "results/test-suite-20261217-grouped-vector.md",
    "results/test-suite-20261217-genis.md",
    "results/test-suite-20261217-genis-xai-packetization.md",
    "results/e1-simargl2021-grouped-vector/manifest.json",
    "results/e1-simargl2021-grouped-vector/summary.csv",
    "results/e1-simargl2021-grouped-vector/classes.csv",
    "results/e1-simargl2021-grouped-vector/run-receipt.json",
    "results/e1-simargl2021-grouped-vector/verification-receipt.json",
    "results/e1-simargl2021-grouped-vector/runtimes/t4-smoke/manifest.json",
    "results/e1-simargl2021-grouped-vector/runtimes/t4-smoke/run-receipt.json",
    "results/e1-simargl2021-grouped-vector/runtimes/t4-smoke/seed42.json",
    "results/e1-simargl2021-grouped-vector/runtimes/t4-smoke/seed42.log",
    "results/e1-simargl2021-grouped-vector/runtimes/g4-repeat/manifest.json",
    "results/e1-simargl2021-grouped-vector/runtimes/g4-repeat/run-receipt.json",
    "results/e1-simargl2021-grouped-vector/runtimes/g4-repeat/seed42.json",
    "results/e1-simargl2021-grouped-vector/runtimes/g4-repeat/seed42.log",
    *GROUPED_SIMARGL_RUN_FILES,
    "simargl-public-e1-strict-forward.md",
    "results/e1-simargl2021-strict-forward/manifest.json",
    "results/e1-simargl2021-strict-forward/summary.csv",
    "results/e1-simargl2021-strict-forward/classes.csv",
    "results/e1-simargl2021-strict-forward/runtime.json",
    "results/e1-simargl2021-strict-forward/strict-preparation.json",
    "results/e1-simargl2021-strict-forward/run-receipt.json",
    "results/e1-simargl2021-strict-forward/knn-exact.json",
    "results/e1-simargl2021-strict-forward/knn-exact-receipt.json",
    "results/e1-simargl2021-strict-forward/knn-gpu-preflight.json",
    *STRICT_SIMARGL_RUN_FILES,
)
REPORT_FILES += (
    "cicids-day-baselines.md",
    "cicids-day-e1-multiseed-progress.md",
    "results/cicids-day-e1-multiseed-progress-20261219.json",
    "results/cicids-day-e1-multiseed-progress-20261219/manifest.json",
    *(f"results/cicids-day-e1-multiseed-progress-20261219/seed{seed}-{day}-{model}.json"
      for seed in (42, 43)
      for day in ("tuesday", "wednesday", "thursday", "friday")
      for model in ("ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm")),
    "results/cicids-day-e1-multiseed-progress-20261219/seed44-tuesday-ada.json",
    "results/cicids-day-e1-multiseed-progress-20261219/seed44-tuesday-knn.json",
    "results/cicids-day-e1-multiseed-complete-20261219.json",
    "results/cicids-day-e1-multiseed-complete-20261219/manifest.json",
    *(f"results/cicids-day-e1-multiseed-complete-20261219/seed{seed}-{day}-{model}.json"
      for seed in (42, 43, 44, 45, 46)
      for day in ("tuesday", "wednesday", "thursday", "friday")
      for model in ("ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm")),
    "cicids2018-two-stage-transfer-protocol.md",
    "cicids2018-two-stage-transfer.md",
    "results/cicids2018-two-stage-freeze-20261219.json",
    "results/cicids2018-two-stage-transfer-20261219.json",
    "results/cicids2018-two-stage-source-replay-20261219.json",
)
SOURCE_FILES = (
    "README.md",
    ".dockerignore",
    "Dockerfile.local",
    "requirements-cicids-day-e1-lock.txt",
    "requirements-docs.txt",
    "scripts/export_thesis_review.py",
    "scripts/local.sh",
    "requirements-core.txt",
    "Framework/nsl_core.py",
    "Framework/cic_core.py",
    "Framework/core_resume.py",
    "Framework/NSL_preprossing.py",
    "Framework/nsl_csv_transform.py",
    "Framework/cic_csv_transform.py",
    "Framework/prep_utils.py",
    "Framework/two_stage.py",
    "Framework/core_job.py",
    "Framework/e3_matched_fpr.py",
    "Framework/e3_prepare.py",
    "Framework/e2_artifacts.py",
    "Framework/core_review_policy.py",
    "Framework/e5_explain_alerts.py",
    "scripts/nsl_demo.py",
    "scripts/core_xai_jobs.py",
    "tests/test_nsl_core.py",
    "tests/test_cic_core.py",
    "tests/test_nsl_csv_transform.py",
    "tests/test_cic_csv_transform.py",
    "tests/test_e5_explain_alerts.py",
    "tests/test_core_resume.py",
    "tests/test_core_review_policy.py",
    "tests/test_two_stage.py",
    "tests/test_e3_prepare.py",
    "tests/test_core_async_xai.py",
    "Framework/cicids2018_two_stage_transfer.py",
    "scripts/audit_cicids2018_transfer_sources.py",
    "tests/test_cicids2018_two_stage_transfer.py",
    "Framework/genis_cfm_join.py",
    "scripts/audit_iomt_cfm_output.py",
    "scripts/audit_iomt_cfm_output_v3.py",
    "scripts/audit_iomt_cfm_output_v4.py",
    "scripts/audit_iomt_protocol_zero_mismatch.py",
    "scripts/convert_iomt_pcap_ip_to_raw.py",
    "scripts/IoMTDirectCfmRunner.java",
    "scripts/score_iomt_stage1_transfer.py",
    "tests/test_iomt_stage1_transfer.py",
    "scripts/summarize_iomt_transfer_v4.py",
    "tests/test_iomt_transfer_v4_summary.py",
    "tests/test_iomt_protocol_zero_mismatch.py",
    "tests/test_iomt_pcap_raw_conversion.py",
    "Framework/iot23_e1_checkpoint_transfer.py",
    "CICIDS-2017/cicids_preprocessing.py",
    "scripts/audit_iot23_cfm_join.py",
    "Framework/e6_packetization.py",
    "Framework/e6_iot23_classic_pcap.py",
    "scripts/map_genis_e1_15.py",
    "scripts/score_genis_e1_15_transfer.py",
    "scripts/audit_cupid_human_preflight.py",
    "scripts/score_cupid_human_stage1_transfer.py",
    "scripts/explain_ctu_idseval6_posthoc.py",
    "scripts/e6_genis_packetization.py",
    "scripts/select_e6_genis_packetization_sample.py",
    "scripts/prepare_e6_genis_packetization_sample.py",
    "scripts/select_e6_iot23_packetization_candidates.py",
    "scripts/prepare_e6_iot23_packetization_sample.py",
    "scripts/prepare_e6_iot23_packetization_variants.py",
    "scripts/score_e6_iot23_packetization.py",
    "scripts/explain_e6_iot23_packetization.py",
    "scripts/score_e6_genis_packetization_pair.py",
    "scripts/score_e6_genis_packetization_sample.py",
    "scripts/explain_e6_genis_packetization_anchors.py",
    "scripts/audit_e6_genis_packetization_explanation_stability.py",
    "scripts/create_e6_genis_packetization_noop_control.py",
    "scripts/audit_e6_genis_packetization_noop.py",
    "requirements-e6-packet.txt",
    "tests/test_genis_cfm_join.py",
    "tests/test_cupid_human_preflight.py",
    "tests/test_iot23_cfm_join.py",
    "tests/test_iot23_e1_checkpoint_transfer.py",
    "tests/test_e6_packetization.py",
    "tests/test_e6_genis_packetization_anchors.py",
    "tests/test_e6_packetization_noop_audit.py",
    "tests/test_e6_iot23_classic_pcap.py",
    "tests/test_iot23_packetization_candidate_selector.py",
    "tests/test_e6_iot23_packetization_scripts.py",
    "tests/test_e6_iot23_packetization_explanations.py",
    "scripts/audit_cyberflow_cfm_join.py",
    "scripts/score_cyberflow_stage1_transfer.py",
    "scripts/audit_medbiot_mirai_preflight.py",
    "scripts/score_medbiot_mirai_transfer.py",
    "scripts/audit_medbiot_mirai_shift.py",
    "scripts/run_medbiot_mirai_cfm.sh",
    "scripts/fetch_cyberflow_archive_members.py",
    "tests/test_cyberflow_stage1_transfer.py",
    "tests/test_cyberflow_cfm_join.py",
    "tests/test_medbiot_mirai_preflight.py",
    "tests/test_medbiot_mirai_shift.py",
    "scripts/run_study.py",
    "tests/test_run_study_plan.py",
    "scripts/audit_ciciomt2024_pcap_test.py",
    "tests/test_audit_ciciomt2024_pcap_test.py",
    "Framework/e6_explanation_audit.py",
    "Framework/e6_stage1_real_neighbors.py",
    "Framework/report_research.py",
    "scripts/package_e5_simargl_grouped.py",
    "scripts/package_e6_simargl_grouped.py",
    "scripts/correct_e6_simargl_metadata.py",
    "tests/test_e6_stage1_simargl_public.py",
    "tests/test_report_research.py",
    "tests/test_research_package.py",
    "RoEduNet-SIMARGL2021/public_forward_e1_prepare.py",
    "RoEduNet-SIMARGL2021/public_archive_audit.py",
    "RoEduNet-SIMARGL2021/public_forward_stage1.py",
    "RoEduNet-SIMARGL2021/public_part2_holdout.py",
    "tests/test_simargl_part2_holdout.py",
    "RoEduNet-SIMARGL2021/public_scenario_holdout.py",
    "Framework/e1_matrix.py",
    "Framework/e1_stage1_bench.py",
    "Framework/All_models.py",
    "Framework/experiment_identity.py",
    "Framework/threshold_audit.py",
    "Framework/simargl2022_core.py",
    "tests/test_simargl2022_core.py",
    "Framework/simargl_cross_version_transfer.py",
    "tests/test_simargl_cross_version_transfer.py",
    "Framework/tabnet_model.py",
    "Framework/stage2.py",
    "Framework/e2_budget_matrix.py",
    "tests/test_tabnet_resume.py",
    "tests/test_stage2.py",
    "tests/test_e2_retry.py",
    "scripts/package_research_results.py",
    "scripts/audit_cicids_day_e1_partial.py",
    "tests/test_audit_cicids_day_e1_partial.py",
    "scripts/verify_simargl_strict_e1.py",
    "scripts/verify_simargl_grouped_e1.py",
    "tests/test_simargl_grouped_e1_verifier.py",
    "scripts/colab_simargl_strict_knn_sklearn.py",
    "scripts/colab_simargl_strict_knn_gpu_preflight.py",
    "scripts/verify_simargl_strict_knn.py",
    "tests/test_verify_simargl_strict_knn.py",
    "scripts/verify_simargl_scenario_holdout.py",
)
SOURCE_FILES += (
    "Framework/ctu_idseval6_transfer.py",
    "tests/test_ctu_idseval6_transfer.py",
    "scripts/report_ctu_idseval6_transfer.py",
    "tests/test_ctu_idseval6_report.py",
    "tests/test_ctu_posthoc_xai.py",
)
REPORT_FILES += (
    # E7/E8, validation tuning, and the E2/E3 rerun with the tuned settings.
    "closeout-20261221.md",
    "results/test-suite-20261222-current-head.md",
    "e7-fine15-cicids.md",
    "e8-unsw-nb15.md",
    "e2-e3-tuned-tabnet.md",
    "tabnet-tuning-protocol.md",
    "results/cicids-raw-duplicates-stage2-20261222.json",
    "results/e2-tuned-20261221/runs.csv",
    "results/e2-tuned-20261221/summary.json",
    "results/e7-fine15-cicids-20261221.json",
    "results/e7-fine15-cicids-per-class-20261221.csv",
    "results/e8-unsw-nb15-20261221.json",
    "results/e8-unsw-nb15-per-class-20261221.csv",
    "results/kmeans-smote-tuning-cic-seed42-best-20261221.json",
    "results/kmeans-smote-tuning-cic-seed42-trials-20261221.json",
    "results/kmeans-smote-tuning-nsl-seed42-best-20261221.json",
    "results/kmeans-smote-tuning-nsl-seed42-trials-20261221.json",
    "results/tabnet-tuning-cic-seed42-best-20261221.json",
    "results/tabnet-tuning-cic-seed42-trials-20261221.json",
    "results/tabnet-tuning-nsl-seed42-best-20261221.json",
    "results/tabnet-tuning-nsl-seed42-trials-20261221.json",
    "results/e3-tuned-20261221/run_e3_all.sh",
    *(f"results/e3-tuned-20261221/{dataset}_{kind}_seed{seed}.json"
      for dataset in ("cicids-2017", "nsl-kdd") for kind in ("single", "two-lgbm", "two-tabnet")
      for seed in range(42, 47)),
)
REPORT_FILES += (
    # Full E1-E6 replay of 22/12 and the E2-E4 aggregates that are now the reported ones.
    "results/colab-full-replay-20261222.md",
    "results/thesis-export-20261222.md",
    "e5-nsl-full-multiseed.md", "e5-cicids-full-multiseed.md",
    *(f"results/colab-full-replay-20261222/{name}" for name in (
        "e1.csv", "e2.csv", "e3.csv", "e4.csv", "e5.csv", "e6.csv",
        "manifest.json", "pip-freeze.txt", "report.md")),
    *(f"results/e2-matched-20261222/{name}" for name in (
        "e2-matched-runs.csv", "e2-matched-classes.csv", "e2-matched-audit.json")),
    *(f"results/e3-matched-20261222/{name}" for name in ("metrics.csv", "classes.csv", "audit.json")),
    *(f"results/e4-review-20261222/{name}" for name in (
        "review-flag.csv", "rare-gate-sweep.csv", "false-alarms-by-type.json")),
    # The 09/12 aggregates stay linked from the result pages as history.
    *(f"results/{folder}/{name}" for folder, names in (
        ("e2-matched", ("e2-matched-runs.csv", "e2-matched-classes.csv", "e2-matched-audit.json")),
        ("e3-matched", ("metrics.csv", "classes.csv", "audit.json")),
        ("e4-review", ("review-flag.csv", "rare-gate-sweep.csv", "false-alarms-by-type.json")),
    ) for name in names),
)
SOURCE_FILES += (
    "Framework/study_report.py",
    "scripts/export_matched_results.py", "tests/test_export_matched_results.py",
    "Framework/alert_narrative.py",
    "Framework/stage1_lime.py",
    "Framework/tabnet_tuning.py", "Framework/tuning_identity.py", "tests/test_tuning_identity.py",
    "docs/source-snapshots/e5_full_nsl-d4eee7a.py",
    "docs/results/tabnet-tuning-nsl-seed42-trials-bound-20261222.json",
    "docs/results/tabnet-tuning-nsl-seed42-best-bound-20261222.json",
    "docs/results/tabnet-tuning-cic-seed42-trials-bound-20261222.json",
    "docs/results/tabnet-tuning-cic-seed42-best-bound-20261222.json",
    "docs/results/kmeans-smote-tuning-nsl-seed42-trials-bound-20261222.json",
    "docs/results/kmeans-smote-tuning-nsl-seed42-best-bound-20261222.json",
    "docs/results/kmeans-smote-tuning-cic-seed42-trials-bound-20261222.json",
    "docs/results/kmeans-smote-tuning-cic-seed42-best-bound-20261222.json",
    "Framework/kmeans_smote_tuning.py",
    "Framework/e7_fine_cicids.py",
    "Framework/e8_unsw_nb15.py",
    "tests/test_study_report.py",
    "tests/test_alert_narrative.py",
    "tests/test_stage1_lime.py",
    "tests/test_tabnet_tuning.py",
    "tests/test_kmeans_smote_tuning.py",
    "tests/test_stage2_tabnet_config.py",
    "tests/test_e2_tabnet_config.py",
    "tests/test_e7_fine_cicids.py",
    "tests/test_e8_unsw_nb15.py",
)
EXPECTED_COUNTS = {".csv": 21, ".png": 11, ".svg": 1}
FIXED_ZIP_TIMESTAMP = (2026, 12, 18, 0, 0, 0)
DEFAULT_AGGREGATE_DIR = Path(".local/runs/published-e6-simargl-grouped-20261218-v8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def member_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    return info


def add_member(archive: zipfile.ZipFile, name: str, content: bytes) -> None:
    archive.writestr(member_info(name), content, compress_type=zipfile.ZIP_DEFLATED)


def verify_report_source_commit(repo: Path, report_source_commit: str) -> None:
    """Require the recorded commit to contain the exact report generator on disk."""
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", report_source_commit):
        raise ValueError("Report source commit must be a 7–40 character Git commit hash")
    try:
        committed = subprocess.run(
            ["git", "show", f"{report_source_commit}:Framework/report_research.py"],
            cwd=repo,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("Report source commit does not contain Framework/report_research.py") from exc
    current_path = repo / "Framework" / "report_research.py"
    if not current_path.is_file() or sha256(committed) != sha256(current_path.read_bytes()):
        raise ValueError(
            "Report source commit does not match the Framework/report_research.py used for packaging"
        )


def latest_full_suite_receipt(docs: Path) -> Path:
    receipts = sorted(
        path for path in (docs / "results").glob("test-suite-*-current-head.md")
        if re.fullmatch(r"test-suite-\d{8}-current-head\.md", path.name)
    )
    if not receipts:
        raise FileNotFoundError("No full-suite current-head receipt is available")
    return receipts[-1]


def build_bundle(repo: Path, aggregate_dir: Path, out_dir: Path,
                 report_source_commit: str,
                 delivery_date: str = "2026-12-19") -> tuple[Path, str, dict[str, int]]:
    try:
        parsed_delivery_date = date.fromisoformat(delivery_date)
    except ValueError as exc:
        raise ValueError("Delivery date must use a valid YYYY-MM-DD date") from exc
    if parsed_delivery_date.isoformat() != delivery_date:
        raise ValueError("Delivery date must use YYYY-MM-DD format")
    verify_report_source_commit(repo, report_source_commit)
    docs = repo / "docs"
    aggregate_dir = aggregate_dir.resolve()
    report_members: list[tuple[str, bytes]] = []
    for relative in REPORT_FILES:
        source = docs / relative
        if not source.is_file():
            raise FileNotFoundError(f"Required report file is missing: {source}")
        report_members.append((f"report/{relative}", source.read_bytes()))
    for relative in SOURCE_FILES:
        source = repo / relative
        if not source.is_file():
            raise FileNotFoundError(f"Required source file is missing: {source}")
        report_members.append((f"source/{relative}", source.read_bytes()))
    suite_receipt_path = latest_full_suite_receipt(docs)
    suite_receipt = suite_receipt_path.read_text(encoding="utf-8")
    suite_match = re.search(r"Result: \*\*([^*]+)\*\*", suite_receipt)
    suite_commit_match = re.search(
        r"(?:Commit under test: `|Source commit: `|Source base: `|based on commit `)([0-9a-f]+)",
        suite_receipt,
    )
    if suite_match is None or suite_commit_match is None:
        raise ValueError(
            f"The latest full-suite receipt lacks a parseable result or commit line: {suite_receipt_path}"
        )
    suite_result = suite_match.group(1)
    suite_commit = suite_commit_match.group(1)

    if not aggregate_dir.is_dir():
        raise FileNotFoundError(f"Aggregate output directory is missing: {aggregate_dir}")
    aggregate_members = [
        (f"aggregate/{path.name}", path.read_bytes())
        for path in sorted(aggregate_dir.iterdir())
        if path.is_file()
    ]
    counts = {
        extension: sum(name.endswith(extension) for name, _ in aggregate_members)
        for extension in EXPECTED_COUNTS
    }
    if counts != EXPECTED_COUNTS:
        raise ValueError(f"Aggregate inventory mismatch: expected {EXPECTED_COUNTS}, got {counts}")

    readme = (
        f"XAI-IDS | Gói kết quả nghiên cứu | {delivery_date}\n\n"
        "Nội dung: report/ chứa handoff, thesis draft ba chương, audit văn liệu, năm tài liệu bàn giao gốc nguyên byte cùng index SHA-256, báo cáo tổng hợp, checklist nghiệm thu, "
        "báo cáo P0 đa lớp cùng bảng summary/per-seed/per-class/confusion/provenance, "
        "inventory local, ma trận thí nghiệm, provenance, runtime và receipt suite; aggregate/ chứa "
        "21 CSV, 11 PNG, 1 SVG do Framework/report_research.py tại mã "
        f"{report_source_commit} sinh ra. Suite phần mềm gần nhất đạt "
        f"{suite_result} on source commit {suite_commit}; see the included suite receipt. "
        "The NSL-KDD and CICIDS-2017 CPU CLIs were re-exercised from existing clean-room bundles: each mixed demo returned 2/4 alerts with 2 explanations, and each clear demo returned 0/2 alerts with Stage 2 skipped; see the two hash-bound receipts and included reproduction runbooks. "
        "The full packet suite passed with the result and source commit recorded in the included latest suite receipt. "
        "Source/ includes the offline NSL/CICIDS Core CLIs, train-only CSV transforms, E1–E6 study orchestrator, TabNet epoch-resume implementation, CICIDS day-audit verifier, and receipt-validation tests. "
        "The primary E1 denominator includes 35 SIMARGL2021 grouped-vector runs. The earlier archive-wide-curated "
        "SIMARGL2021 result is historical. SIMARGL2022 capture-day and SIMARGL2021 strict-forward are separate "
        "supplemental results. The part-2 SIMARGL2021 file/date holdout trained on part 1 and tested 118,718 new DoS plus 576,076 Normal feature/label pairs. Across five repeated model seeds, source-row-weighted FNR was 46.6280% and distinct-pair FNR was 23.8700%; this is not five independent holdouts and the CSV has no validated session ID/raw PCAP provenance. See report/simargl-public-part2-holdout.md and its hash-bound receipt. Strict-forward adds 30 seeded runs across six models plus one deterministic exact "
        "scikit-learn KNN result; LightGBM detected 9/39 novel test attacks, while KNN and the other five models "
        "detected none. A separate five-seed R-U-Dead-Yet-to-Slowloris scenario holdout detected 19,785 novel Slowloris vectors with zero misses; its row-weighted test FPR was 1.27–1.43%. This is within the same archive, validation has no DoS, and it is not a capture/session holdout. KNN is one run because its estimator has no random state. The grouped-vector split keeps conflicting-label vectors together but is "
        "random by vector, not an independent capture/session holdout. The supplemental CICIDS capture-day audit now has 140/140 verified model/day/seed receipts across five seeds; it is descriptive on previously examined days and does not change E1's denominator. See report/cicids-day-e1-multiseed-progress.md and its complete receipts.\n\n"
        "A separate post-hoc SIMARGL2021 public-LABEL Core Stage 1 model was transferred to all 30,148,258 SIMARGL2022 v1 ALERT publisher rows with its source scaler, encoder and validation threshold frozen: FPR 29.27%, FNR 60.64%, ROC-AUC 0.6840; all 6,425,161 DoS rows were missed, while Port Scanning recall was 99.998%. The target archive had been used in prior SIMARGL2022 E1/Core work, so this is not confirmatory and does not change the SIMARGL2021 E1 denominator. The receipt binds the model, source bundle, target archive, inventory, member hashes and runner. See report/simargl-cross-version-transfer.md.\n\n"
        "A separate post-hoc CICIDS2017 E1/E2 15-feature to CICIDS2018 two-stage transfer scored all 63,195,145 rows across 10/10 archive members with five locked seeds. Stage 1 mean FNR was 80.24% ± 8.95 pp, FPR 8.01% ± 2.03 pp, AUC 0.6552 ± 0.0629; end-to-end macro-F1 was 0.2778 ± 0.0797 over supported classes. CICIDS2018 has no standalone PortScan support. This target archive was already examined by the separate seven-feature binary transfer; results remain exploratory and do not change the primary E1 denominator. See report/cicids2018-two-stage-transfer.md and its archive/source/freeze-bound receipts.\n\n"
        "A score-blind CUPID human-flow transfer used the official 247,382-row labelled CSV and the five frozen CICIDS E1 LightGBM models, source transform and validation thresholds. Mean FNR was 89.85% (SD 7.00 pp), FPR 7.79% (SD 0.45 pp), ROC-AUC 0.6716 (SD 0.0496), and F1 0.1442 (SD 0.0925). The publisher labels were retained after correcting a preflight assumption that benign surfing rows could not share tester source IPs; no model had been loaded at that initial stop. The CSV has no usable capture/session key and its exact CICFlowMeter version is not pinned, so this is exploratory row-level transfer, not confirmatory holdout evidence. It does not change the primary SIMARGL2021 public-LABEL denominator. See report/cupid-human-stage1-transfer-20261220.md, protocol, preflight and transfer receipts.\n\n"
        "P0 correction: 70 previously verified NSL/CICIDS runs are retained; SIMARGL2021 P0 was rerun on a grouped-vector split that retains 2,773 conflicting-label vector groups and keeps feature hashes within one partition. All 35 runs were receipt-verified locally after Colab T4 execution. Test macro-F1 is highest for KNN (0.9016), but Port Scanning recall is 0.6289; DNN reaches 0.9586 Port Scanning recall. This random-vector split is not capture/session holdout. The previous curated SIMARGL P0 rows are superseded. See report/results/p0-simargl2021-grouped-v1/.\n\nE5 Stage 1 on the grouped-vector SIMARGL split explained 196,207/196,207 routed alert instances across five seeds; mean LIME R² was 0.1854 and TreeSHAP maximum additivity error was 1.21e-13. E6 Stage 1 evaluated 90 anchors across five model seeds; LIME MAE on real validation neighbors was 0.640 versus 0.075 for the constant baseline, a negative fidelity result. The E6 result JSON has a stale test_scope text field; the report records this metadata issue and the hash-bound inputs/refit receipts match grouped-vector E1. See e5-simargl-public-grouped-vector.md and e6-simargl-grouped-vector-stage1.md.\n\nSIMARGL2022 v1 ALERT now also has a separate offline Stage 1 Core adapter, trained on the strict capture-day split. Its seed-42 test had 0/14 missed Port Scanning attacks, 1.385% FPR (951 false positives), and no DoS support; this does not replace SIMARGL2021 public-LABEL in the primary E1 denominator. The model bundle remains outside this aggregate ZIP; source, aggregate evaluation, unlabeled inference smoke test and relocated-bundle parity receipt are included in core-simargl2022-reproduce.md.\n\n"
        "Giới hạn: test phần mềm không phải metric nghiên cứu. Các kết quả dùng "
        "split đã nghiên cứu, không thay capture độc lập. SIMARGL2021 public v1 "
        "LABEL là mẫu số chính; SIMARGL2022 ALERT báo riêng. Chưa có reviewer "
        "SOC chấm packet mù, capture mới đủ lớp, hoặc xác nhận SLA/live IDS. "
        "PCAP CICIDS Tuesday đã được hash-verify và CICFlowMeter chạy trên toàn "
        "capture. Có 219.809 flow khớp signature exploratory, nhưng 50.128 còn "
        "mơ hồ, 112.921 không có khóa và không dòng nào trùng đủ 77 feature; "
        "nghiên cứu độc lập ghi CSV CICIDS2017 gốc dùng extractor cũ không còn "
        "trong source công khai, nên không thể exact-reproduce từ PCAP bằng mã hiện có. "
        "Đã thêm controlled PCAP pipeline check riêng: 260 flow rows tạo sẵn, 60 biến thể nhãn-giữ-nguyên, 5 seed; classifier score không đổi. Runner không tính XAI trên flow tổng hợp; test chỉ kiểm pipeline, không phải faithfulness evidence. E6 feature deletion mới chạy đủ 5 seed trên real test anchors ở ba nguồn Stage 1 và hai nguồn Stage 2; top-5 có score sensitivity cao hơn random replacement controls. Vì feature replacement có thể tạo hybrid flow, đây không chứng minh operational faithfulness hoặc quan hệ nhân quả. "
        "IoT-23 Capture 8 transfer exploratory trên 2.498 hàng (FNR 100%, FPR 56,15%) được đưa vào report cùng join receipts, nhưng không thuộc E1 và không đóng E6. Chưa coi partial join CICIDS gốc hoặc interval join IoT-23 là flow mapping ground truth. Xem E6 PCAP pilot, IoT-23 audit, controlled-testbench report và JSON aggregate trong report/. "
        "A score-blind IoT-23 Capture 3 packetization sensitivity is also included: 38 label-window-matched pairs remained from the frozen 20-per-class sample, with 24/190 model/flow decisions changing across five CICIDS seeds. Paired TreeSHAP top-5 Jaccard was 0.797 ± 0.027 SD across seeds; all decision flips had a probability within 0.000629 of the locked threshold. This is exploratory external sensitivity, not a prevalence estimate, independently adjudicated holdout, or primary-denominator result. See report/e6-iot23-capture3-packetization.md and the aggregate TreeSHAP receipt. "
        "Supplementary IoMT-TrafficData v3 extraction completed on all ten pinned captures (1,984,974 CSV rows) using raw-IP normalization and one CICFlowMeter JVM per capture. Its score-blind gate failed on five Protocol=0 Net Scan rows with zero ports and zero total packet bytes despite 40–50 packet counts per direction. A separate source audit found no Protocol=0 packet in the hash-bound raw-IP PCAP, so the frozen scorer remains blocked; no source model was loaded and no target metric is reported. It remains post-hoc exploratory and does not change the SIMARGL2021 LABEL denominator. See the included v3 protocol, audit receipt and report. "
        "IoT-23 v2 packetization support preflights failed before packet extraction or model scoring: Capture 48 had 0 Normal, Capture 7 had 3 Normal/19 Attack, and Capture 60 had 0 Normal/51 Attack under the frozen payload-bearing TCP rule. Capture 60 v1 stopped on an unlabeled conn.log header; protocol v2 used the publisher-labeled file before parsing flow rows. These are outside E1/E6 denominators; no rule was relaxed and classes were not mixed across captures. See the included score-blind protocols and aggregate receipts. "
        "Đọc acceptance-checklist.md và data-provenance-and-holdout.md trước khi "
        "trích dẫn. CICIDS2017 improved→TRUST Lab đã chấm đủ 4.501.678 dòng "
        "trên 16 session, FNR 99.6417%, FPR 0.2168%, AUC 0.5951; đây là kết quả "
        "external Stage 1 âm tính, không thuộc mẫu số E1 hay xác nhận live IDS. "
        "Dùng PortScan recovered ZIP do tác giả phát hành; manifest và metric "
        "chi tiết trong report/. CIC-ToN-IoT UQ CICFlowMeter-v4 đã chấm 5 seed trên "
        "5.351.760 flow; FNR 99.8312%, recall 0.1688%, AUC 0.2188. Đây là negative "
        "Stage 1 transfer ngoài E1; inventory khớp trang UQ hiện hành. Preflight legacy "
        "được giữ và đánh dấu superseded trong report/. CICIDS→CIC-UNSW là transfer âm tính, "
        "FNR >95%; nhóm timestamp chưa xác minh capture/session split, xem report và receipt. "
        "Bổ sung FlowLint v4.0 exploratory audit trên CSV CICIDS local: cờ packet length >1514 "
        "liên hệ label nhưng CSV local khác hash corpus paper. E1 LightGBM sensitivity cùng row split "
        "gần như giữ nguyên FNR khi bỏ riêng Max Packet Length; bỏ nhóm packet-size/byte còn FNR "
        "0.0448%. Không phải capture holdout; xem report/cicids-flowlint-sensitivity.md và receipt JSON. "
        "TRUST Lab shift diagnostic tái lập counts transfer và source Friday lock; source validation FNR "
        "đã là 62.6854%, target 99.6417%. PSI/TreeSHAP packet-length mô tả shift, không chứng minh nhân quả; "
        "ROC frontier hậu kiểm chỉ cho recall 0.775% ở FPR cap 1% và 13.19% ở cap 10%; cutoff này không "
        "dùng để chọn/deploy. Xem report/trustlab-shift-diagnostic.md và expanded JSON receipt.\n\n"
        "E6 GeNIS packetization đã được rerun sau khi sửa lỗi đếm Ethernet padding như TCP payload. Không dùng kết quả cũ +3 byte/Jaccard 0.785. Bản sửa có 835 variant packets, 0 byte/window feature deltas, 15/100 frozen decision flips, paired TreeSHAP top-5 Jaccard 0.769, Spearman 0.927 và signed cosine 0.987. No-op control giữ 560/560 packet records và 20/20 original CSV byte-identical nhưng không tự phát hiện padding bug. Đây là sensitivity diagnostic khám phá ngoài E6 denominator, không phải faithfulness estimate, capture holdout hay vận hành thực tế. Reports, corrected receipts, protocol/code/input/model hashes nằm trong report/.\n\n"
        "GeNIS PCAP transfer dùng CICFlowMeter 4.0 và strict tuple/window join trên capture chọn sau preflight. Phép 7 feature cũ cho FNR 100% ở SMB/UDP. Follow-up dùng 15 feature với saved CICIDS Core Stage 1 models có E1 metric parity: model khớp bundle và score-array hashes, replay dự đoán chính xác; threshold, best iteration và metrics validation/test nguồn khớp receipt E1. Receipt không lưu model SHA nên không xác nhận được bitwise identity với checkpoint E1 lịch sử. FNR transfer trung bình 0% ở FTP/UDP nhưng benign FPR 18,1–45,1% theo seed; SMB có độ biến thiên cao. Đây là transfer khám phá ngoài E1/E6, không evidence production. Xem report/genis-multicapture-transfer.md và JSON bổ sung.\n\n"
        "CyberFlowIoT-GICAP exploratory Stage 1 transfer: strict CICFlowMeter-to-publisher join mapped 4,660 benign and 1,002 Nmap Recon flows from two selected captures. Five frozen CICIDS models had mean FNR 67.625% (SD 24.399 pp), FPR 0.850% (SD 1.806 pp), and AUC 0.9845 (SD 0.0183). High ranking AUC did not produce stable thresholded recall. NFStream-to-CICFlowMeter extractor shift, capture selection, and label provenance limit inference. This result is outside E1/E6 denominators. See report/e6-cyberflow-external-transfer.md and aggregate receipts.\n\n"
        "CyberFlowIoT second-session follow-up used the score-blind protocol locked before reading target rows/scores. Five frozen CICIDS E1 models scored 7,956 strict-joined flows (4,955 benign, 3,001 Nmap malicious) from one additional benign and one Nmap session. Mean FNR was 52.209% (SD 28.477 pp), FPR 0.783% (SD 1.471 pp), recall 47.791% (SD 28.477 pp), and AUC 0.9941 (SD 0.0095). Per-seed recall varied sharply. This is post-hoc within-dataset evidence with NFStream-to-CICFlowMeter shift, outside E1/E6; it does not establish independent capture replication or operational fitness. See report/cyberflow-cross-capture-protocol-20261219.md and report/e6-cyberflow-cross-capture-followup.md.\n\n"

        "CyberFlowIoT third-session follow-up locked its protocol before fetching target flows/scores. Five frozen CICIDS E1 models scored 7,837 strict-joined flows (4,835 benign, 3,002 Nmap malicious) from benign session 00003 and Nmap session 30. Mean FNR was 52.225% (SD 28.468 pp), FPR 0.534% (SD 1.000 pp), recall 47.775% (SD 28.468 pp), and AUC 0.9956 (SD 0.0064). Seed-level thresholded recall varied sharply. This is post-hoc within-dataset evidence with NFStream-to-CICFlowMeter shift, outside E1/E6; it is not a new-dataset holdout or operational validation. See report/cyberflow-third-session-transfer-protocol-20261220.md and report/e6-cyberflow-third-session-followup.md.\n\n"
        "A separate CTU-IDSEVAL-6 v1 cross-dataset/cross-extractor Stage 1 diagnostic scored the five frozen CICIDS E1 LightGBM models on six captures after a score-blind join gate. Of 182,931 CICFlowMeter 4.0 rows, 15,238 (8.33%) joined to publisher Zeek labels; the binary set contained 762 Normal and 12,264 Attack, with 2,212 Background rows excluded. Mean FPR was 0.63% (SD 0.06 pp), FNR 85.27% (SD 7.83 pp), and pooled AUC 0.871 (SD 0.035); malware-1 capture AUC was 0.008. Low, capture-dependent join coverage, publisher labels, and unknown source extractor provenance make this exploratory negative transfer evidence, not a confirmatory holdout or operational test. It does not alter E1's SIMARGL2021 LABEL denominator. See report/ctu-idseval6-stage1-transfer.md and the protocol/preflight/score receipts.\n\n"
        "A post-hoc CTU TreeSHAP diagnostic then explained all 13,026 binary-scored joined rows with each of the same five frozen CICIDS E1 LightGBM seeds (65,130 row-seed explanations). Raw-margin additivity error was at most 5.33e-14, under the locked 1e-8 tolerance. Among publisher-labeled attacks, 10,457 rows on average were missed at the frozen seed-specific thresholds; false-negative explanations most often ranked Destination Port, Packet Length Mean, Init_Win_bytes_backward and Bwd Packet Length Mean in their top five. These are descriptions of frozen model outputs, not causes of attacks or proof of explanation faithfulness; labels, join coverage and extractor provenance retain the limits above. This analysis is post-hoc and outside all acceptance denominators. See report/results/ctu-idseval6-posthoc-xai-20261220.md and its protocol/receipt.\n\n"
        "A score-blind MedBIoT Mirai lock transfer then scored the same five frozen CICIDS E1 models on two publisher-labeled captures re-extracted with CICFlowMeter 4.0. The benign capture yielded 43,685 eligible rows and mean FPR 20.35% (SD 44.36 pp); seed 43 alone marked 99.70% benign rows as alerts, while the other seeds ranged 0.42–0.59%. The Mirai C&C capture yielded 382 eligible rows and mean FNR 29.32% (SD 0.26 pp). Because labels are capture-level and each file has one class, the captures remain separate and AUC is undefined. A post-score univariate PSI description found large marginal shifts (largest PSI 18.00 benign, 9.53 attack) using source-train-only bins; it is not causal or multivariate evidence. This post-hoc diagnostic is outside E1/E6 and is not independently adjudicated holdout evidence. See report/e6-medbiot-mirai-lock-transfer.md, protocol/amendment, and receipts.\n\n"
        "Không chứa PCAP thô, checkpoint, model bundle hoặc full per-flow "
        "CICFlowMeter CSV. Một số receipts có per-case score/delta summaries "
        "và hashes. MANIFEST.sha256 ghi hash từng thành viên; file .zip.sha256 bên "
        "ngoài ghi hash ZIP.\n"
    ).encode("utf-8")

    out_dir.mkdir(parents=True, exist_ok=True)
    review_pdf_paths = [out_dir / filename for filename in REVIEW_PDF_FILES]
    review_pdf_present = [path.is_file() for path in review_pdf_paths]
    if any(review_pdf_present) and not all(review_pdf_present):
        raise ValueError("Both PTIT review PDFs must be present to package them")
    review_pdf_members: list[tuple[str, bytes]] = []
    if all(review_pdf_present):
        for path in review_pdf_paths:
            if path.is_symlink():
                raise ValueError(f"Review PDF must not be a symlink: {path}")
            review_pdf_members.append((f"review/{path.name}", path.read_bytes()))
        readme += (
            "\nBoth PTIT review PDFs are included under review/. The declaration "
            "remains unsigned.\n"
        ).encode("utf-8")

    members = [
        ("README.txt", readme), *report_members, *aggregate_members,
        *review_pdf_members,
    ]
    manifest = "".join(
        f"{sha256(content)}  {name}\n"
        for name, content in sorted(members, key=lambda item: item[0])
    ).encode("utf-8")

    archive_path = out_dir / f"xai-ids-research-results-{delivery_date}.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, content in members:
            add_member(archive, name, content)
        add_member(archive, "MANIFEST.sha256", manifest)

    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC validation failed")
        for line in archive.read("MANIFEST.sha256").decode("utf-8").splitlines():
            expected_hash, name = line.split("  ", 1)
            if sha256(archive.read(name)) != expected_hash:
                raise ValueError(f"ZIP member hash mismatch: {name}")

    digest = sha256(archive_path.read_bytes())
    archive_path.with_suffix(".zip.sha256").write_text(
        f"{digest}  {archive_path.name}\n", encoding="utf-8"
    )
    return archive_path, digest, counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--aggregate-dir", type=Path,
        default=DEFAULT_AGGREGATE_DIR,
    )
    parser.add_argument(
        "--out-dir", type=Path,
        default=Path(".local/runs/final-delivery-20261218"),
    )
    parser.add_argument(
        "--report-source-commit", required=True,
        help="Commit of Framework/report_research.py that generated the aggregate tables and plots.",
    )
    parser.add_argument(
        "--delivery-date", default="2026-12-19",
        help="Date in YYYY-MM-DD format used for the archive filename and README (default: 2026-12-19).",
    )
    args = parser.parse_args()
    archive, digest, counts = build_bundle(
        Path.cwd(), args.aggregate_dir, args.out_dir, args.report_source_commit,
        args.delivery_date,
    )
    print(f"archive={archive.resolve()}")
    print(f"aggregate_counts={counts}")
    print(f"sha256={digest}")


if __name__ == "__main__":
    main()
