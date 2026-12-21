# Receipt: research package suite on current handoff

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `600558a` (IoT-PRISM and current runtime receipts added to the final handoff bundle); tested packaging-script SHA-256: `0646504529863b0a068ba2c6bbd453e672e44db89a2c22fa12f867bfb9c922bf`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 4.67s** on the 27-page thesis PDF, E3 runner/tests, citation audit, current local-runtime recheck, and IoT-PRISM v1.3 feature-preflight receipts.
- Scope: result-package construction, automatic inclusion and hash verification of both PTIT review PDFs, including the framed covers and embedded official logo, E3 preparation runner/marker tests/runbook, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, IoT-PRISM preflight report and JSON receipt, local runtime and Colab status rechecks, local PCAP hash recheck, official CICIoMT2024 form and Kaggle feature rechecks, CICIoT2023 official access recheck, and CIC-DDoS2019 official/mirror access audit. This targeted suite is not a rerun of the full 470-test suite.
- Captured output: `.... [100%]` / `4 passed in 4.67s`.
