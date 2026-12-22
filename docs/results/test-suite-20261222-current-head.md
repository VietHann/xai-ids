# Full packet suite, 2026-12-22

- Commit under test: `ee7c7f6`. The suite ran on the working tree just before this commit was made; the only change left out of the commit was one line in `.gitignore`.
- Runtime: Docker image `xai-ids:packet`; Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **549 passed, 0 skipped, 934 warnings in 90.19 seconds**.

The E1-E6 replay on Colab of 2026-12-22 (code `98ca5b3`) finished with exit code 0 and no missing datasets. Its numbers have not yet been compared with the published runs, so no replay receipt is recorded here.
