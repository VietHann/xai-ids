# Test receipt: resumable E5 Stage 1 LIME runner

- Date: 2026-12-16
- Command: `scripts/local.sh run python -m pytest -q`
- Result: **265 passed, 5 warnings, 42.09 seconds**.
- Targeted command: `scripts/local.sh run python -m pytest -q tests/test_e5_stage1_lime.py tests/test_e5_stage1_multiseed.py tests/test_e5_simargl_public.py`
- Targeted result: **9 passed, 1 PytestCacheWarning, 2.89 seconds**.
- Syntax check: `python3 -m compileall -q Framework/e5_stage1_lime.py Framework/e5_stage1_multiseed.py Framework/e5_simargl_public.py tests/test_e5_stage1_lime.py` passed.

Tests cover grouped one-hot handling, probability-target parity, empty distributions, and seed-subset validation. The full seed list remains fixed in the run manifest while `--execute-seeds` runs selected seeds individually. Completed seed JSONL and summaries can be checked and reused after interruption; a partial run writes `progress.json` and does not publish an aggregate summary until every configured seed is complete.

The five full-suite warnings are the existing SciPy sparse import deprecation, PyTorch TabNet best-weight/device notices, and pytest cache write warning in the read-only container. At the time of this software receipt, no new full-alert E5 Stage 1 LIME census had completed.

**Follow-up, 2026-12-16:** The full census has since completed 15/15 dataset × seed runs on Colab. See [the research result, aggregate metrics, and data receipts](../e5-stage1-lime-full-census.md). This follow-up does not change the software test counts above.
