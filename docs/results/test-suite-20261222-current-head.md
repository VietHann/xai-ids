# Full packet suite, 2026-12-22

- Commit under test: `adb5d07`. The suite ran on the working tree just before this commit was made; the only change left out of the commit was one line in `.gitignore`.
- Runtime: Docker image `xai-ids:packet`; Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **553 passed, 0 skipped, 934 warnings in 68.52 seconds**.

The E1-E6 replay on Colab of 2026-12-22 (code `98ca5b3`) and its comparison with the published runs are recorded in [its receipt](colab-full-replay-20261222.md).
