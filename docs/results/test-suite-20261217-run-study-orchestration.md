# Full software suite after SIMARGL study-plan integration

- Result: **313 passed, 4 warnings, 31.86 seconds**.
- Scope: full repository suite after connecting SIMARGL2021 public-LABEL E5 and E6 Stage 1 runners to `scripts/run_study.py` and updating the deterministic package receipt.
- Targeted plan tests: **5 passed**.
- The plan-only audit showed E1 first, then SIMARGL E5 and E6 Stage 1 using the same prepared public-LABEL split and E1 result directory.

The four warnings are existing SciPy/PyTorch TabNet notices. This receipt verifies software behavior and orchestration wiring only. It does not rerun model training, establish capture independence, or change the study's stated dataset and explanation limitations.
