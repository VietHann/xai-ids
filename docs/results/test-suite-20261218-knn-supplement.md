# Full software suite after strict-forward KNN supplement

- Result: **355 passed, 1 skipped, 4 warnings, 67.33 seconds**.
- Commit under test: `d83d4cc` (`Complete exact SIMARGL strict-forward KNN`).
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker context `kiri`, default `xai-ids:core` image, Python 3.12.16, CPU, 2 vCPU and 7 GiB per the wrapper defaults.
- Targeted package/verifier regression: `scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py tests/test_verify_simargl_strict_knn.py` → **5 passed in 2.39 seconds**.
- The full suite completed without failed tests. One Scapy-dependent module was skipped; four warnings came from the existing TabNet test path.

This suite checks software behavior; it does not establish capture independence,
label validity, transfer performance, or operational XAI faithfulness.
