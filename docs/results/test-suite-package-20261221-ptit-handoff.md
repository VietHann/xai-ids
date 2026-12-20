# Receipt: package suite after PTIT handoff update

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `580907d952a2629d2acb724e4647ffbf2f6271f7`; tested packaging-script SHA-256: `5be8cd5a063c1b3e06ae30e34e45f07b5ea7a0d3ca514874e6da3785a6609daa`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 4.63s**
- Scope: result-package construction, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. This targeted suite validates the packaging-script inventory change that adds `thesis-extract.md`; it is not a rerun of the full 465-test suite.
- Captured output: `.... [100%]` / `4 passed in 4.63s`.
