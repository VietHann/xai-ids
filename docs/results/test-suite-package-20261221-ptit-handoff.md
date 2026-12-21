# Receipt: research package suite on current handoff

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `4756be1` plus the Colab reauthentication handoff update; tested packaging-script SHA-256: `b797de28dbbd31a50447b5ecfd9637f8924da1ef161a86be6e3c64fda6944a29`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 4.99s**
- Scope: result-package construction, automatic inclusion and hash verification of both available PTIT review PDFs, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, Colab status audits (including the account reauthentication check), local PCAP hash recheck, and official CICIoMT2024 download-form and Kaggle test-feature rechecks. This targeted suite is not a rerun of the full 465-test suite.
- Captured output: `.... [100%]` / `4 passed in 4.99s`.
