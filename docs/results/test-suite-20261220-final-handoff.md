# Final handoff tree full-suite verification

- Date: 2026-12-20.
- Tested repository commit: `a435758` (`docs: record final-tree suite verification`).
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **462 passed, 0 skipped, 19 warnings in 78.31 seconds**.
- Environment: local Docker `xai-ids:packet`, Python 3.12, 2 vCPU and 7 GiB.
- This run includes the repository after removing `Framework/KDDTest+.txt` from Git tracking. The local copy remains present and ignored; data acquisition is covered by `scripts/acquire_nsl.py` and the README command.
- The suite covers unit/integration/CLI/package, provenance and manifest checks, resume/parity, report generation, packetization, transfer receipt validation, and E5 legacy manifest resume.
- Warnings are upstream Matplotlib/PyParsing, SciPy and TabNet deprecations/device notices.
- Earlier same-day full-suite runs are retained in [the E5 legacy-resume receipt](test-suite-20261220-e5-legacy-resume.md).
