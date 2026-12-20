# Full suite after E5 manifest resume compatibility

- Date: 2026-12-20
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result on final tree: **462 passed, 0 skipped, 19 warnings in 59.06 seconds**.
- Tested repository commit: `244e440`; local `Framework/KDDTest+.txt` was present but ignored and untracked.
- Earlier run on the same code state: **462 passed, 0 skipped, 19 warnings in 61.71 seconds**.
- Tested source snapshot: code state committed as `528fff4`; `d71e131` is a documentation-only follow-up.
- Scope: full repository suite after adding the exact legacy E5 manifest resume check and tracked source snapshots.
- Targeted check: `scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_e5_simargl_public.py` → **3 passed in 4.79 seconds**.
- The first full-suite attempt used the `core` image and stopped at collection because Scapy is absent there. The packet image run above completed the suite; the final-tree rerun confirms the repository after removing the NSL-KDD test file from Git tracking.
- Warnings were Matplotlib/PyParsing and PyTorch TabNet deprecations/device notices; no test failed.

Superseded as the latest suite receipt by [the thesis tables and figure full-suite run](test-suite-20261220-final-completion-audit.md).
