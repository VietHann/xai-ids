# Receipt: research package suite on current handoff

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `5b2cd73` (source-archive smoke verification and final handoff docs); tested packaging-script SHA-256: `adcd2d2de2739fd01e6a5bba566cc78e3b8177cb59a0621545b4c1c5274884f1`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 4.96s** on the 27-page thesis PDF, E3 runner/tests, citation audit and current local-runtime inventory.
- Scope: result-package construction, automatic inclusion and hash verification of both PTIT review PDFs, including the framed covers and embedded official logo, E3 preparation runner/marker tests/runbook, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, Colab status audits (including the account reauthentication check), local PCAP hash recheck, official CICIoMT2024 form and Kaggle feature rechecks, CICIoT2023 official access recheck, and CIC-DDoS2019 official/mirror access audit. This targeted suite is not a rerun of the full 470-test suite.
- Captured output: `.... [100%]` / `4 passed in 4.96s`.
