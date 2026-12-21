# Receipt: research package suite on current handoff

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `4abaa0c` (current-receipt inclusion assertions added to package builder and tests); packaging-script SHA-256: `e67bcf9625c42795ce4d121f8856985bc2a221de447d0555ca4109e5aabbb7ed`; package-test SHA-256: `ba1c70bdfb12908e72b6dd3f77329ca9b5c4d623ad88fb944aebd182c59341de`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 5.11s** on the 27-page thesis PDF, E3 runner/tests, citation audit, current local-runtime recheck, and IoT-PRISM v1.3 feature-preflight receipts.
- Scope: result-package construction, automatic inclusion and hash verification of both PTIT review PDFs, including the framed covers and embedded official logo, E3 preparation runner/marker tests/runbook, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, IoT-PRISM preflight report and JSON receipt, local runtime and Colab status rechecks, local PCAP hash recheck, official CICIoMT2024 form and Kaggle feature rechecks, CICIoT2023 official access recheck, and CIC-DDoS2019 official/mirror access audit. This targeted suite is not a rerun of the full 470-test suite.
- Captured output: `.... [100%]` / `4 passed in 5.11s`.
- Recheck from the extracted source archive at commit `544b61f` (pre-receipt-update ZIP SHA-256 `2b4158c8fc0f1ad6b86dab61749f9504344e2905d48ba0a5de157f4df1f74b6d`): the package suite passed **4/4 in 4.98s** in `xai-ids:packet`.

## Current handoff recheck

- Full checkout suite on code commit `04fb483`: **473 passed, 0 skipped, 19 warnings in 78.18s** ([receipt](test-suite-20261221-current-head.md)).
- Extracted source snapshot at `858a432`: **472 passed, 1 skipped, 19 warnings in 70.32s**; the package suite passed **4/4 in 4.24s** ([source archive receipt](test-suite-source-archive-20261221.md)). The skip is the verifier for a prepared SIMARGL artifact that is local-only.
- Final source snapshot `84b5d94` changes documentation only after that full-suite run. Its exact extracted archive passed this package suite **4/4 in 7.94s**.
