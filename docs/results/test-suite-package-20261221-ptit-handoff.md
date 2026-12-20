# Receipt: package suite after PTIT handoff update

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `8e8ccc9`; tested packaging-script SHA-256: `43ac2d0659d649cc06b5058bc703a2e43c7d541d9ee800294d818a7f36b9dff5`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 3.85s**
- Scope: result-package construction, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. This targeted suite validates the packaging-script inventory change that adds `thesis-extract.md`; it is not a rerun of the full 465-test suite.
- Captured output: `.... [100%]` / `4 passed in 3.85s`.
