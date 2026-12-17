# Full software suite after SIMARGL strict-forward handoff

- Result: **353 passed, 1 skipped, 4 warnings, 45.05 seconds** on 18 December 2026.
- Commit under test: `f3e405d` (`Add SIMARGL strict temporal E1 sensitivity`).
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker context `kiri`, default `xai-ids:core` image, Python 3.12.16, CPU, 2 vCPU and 7 GiB per the wrapper defaults.
- Dependency check: `scripts/local.sh run python -m pip check` → `No broken requirements found.`
- The full repository suite completed with the one skip and four warnings emitted by pytest; no test failed.

This suite checks software behavior at the current commit. It does not establish
capture independence, dataset-label validity, model transfer utility, XAI
faithfulness, analyst usefulness, or production performance.
