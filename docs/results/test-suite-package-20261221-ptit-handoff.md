# Receipt: package suite after PTIT handoff update

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `345217f`; tested packaging-script SHA-256: `342ede3d70de2a8860b50e101bf525a305c3745e2ad4634868322e09de085df6`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 4.03s**
- Scope: result-package construction, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, and current Colab status audit. This targeted suite is not a rerun of the full 465-test suite.
- Captured output: `.... [100%]` / `4 passed in 4.03s`.
