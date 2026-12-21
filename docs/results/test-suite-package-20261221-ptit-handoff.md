# Receipt: package suite after PTIT handoff update

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `59e9dc5`; tested packaging-script SHA-256: `91230ab5a331a15c6c975bafa1fde50d90564a7c54592631ef37236a9765bedd`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 5.09s**
- Scope: result-package construction, automatic inclusion and hash verification of both available PTIT review PDFs, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, Colab status audit, and current local PCAP hash recheck. This targeted suite is not a rerun of the full 465-test suite.
- Captured output: `.... [100%]` / `4 passed in 5.09s`.
