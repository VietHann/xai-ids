# Test receipt: E5 Stage 1 LIME runner

- Date: 2026-12-15
- Command: `scripts/local.sh run python -m pytest -q`
- Result: **264 passed, 5 warnings, 48.05 seconds**.
- Targeted command: `scripts/local.sh run python -m pytest -q tests/test_e5_stage1_lime.py tests/test_e5_stage1_multiseed.py tests/test_e5_simargl_public.py`
- Targeted result: **8 passed, 1 PytestCacheWarning, 3.29 seconds**.
- Syntax check: `python3 -m compileall -q Framework/e5_stage1_lime.py Framework/e5_stage1_multiseed.py Framework/e5_simargl_public.py tests/test_e5_stage1_lime.py` passed.

The new tests exercise the Stage 1 LIME probability target, grouped SIMARGL protocol one-hot inputs, anchor-score parity rejection, and empty per-alert distributions. A real-data API smoke loaded the existing SIMARGL2021 public-LABEL seed-42 model and prepared split, then explained 8 routed rows with 500 perturbations each; all calls passed anchor-score parity (mean call time 13.42 ms). The smoke used a temporary 0.5 selection threshold and is only a code-path check: its 8-row LIME R² mean is not a study result. The five full-suite warnings are the existing SciPy sparse import deprecation, PyTorch TabNet best-weight/device notices, and pytest cache write warning in the read-only container.

This receipt validates software only. It does **not** certify a full-alert Stage 1 LIME E5 run. No new E5 census was run; the updated runner has not produced a result artifact. Colab OAuth is not authenticated in this CLI session, so no remote runtime/job has been created.
