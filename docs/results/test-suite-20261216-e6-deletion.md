# Test suite receipt · E6 deletion work

- Command: `python3 -m pytest -q`
- Runtime: Google Colab CPU, 2 vCPUs; Python 3.13.18; scikit-learn 1.6.1.
- Result: **288 passed, 18 warnings, 99.55 seconds**.
- Coverage includes the E6 feature-deletion helper, SIMARGL2021 public-LABEL receipt checks, Stage 1/2 report readers, and TabNet serialization.
- TabNet save/load comparison uses `rtol=1e-5, atol=1e-6`; Colab CPU produced a maximum absolute probability difference of `4.1e-7` after reloading. This checks floating-point equivalence within tolerance rather than bitwise identity.
- The run used the checked-out source archive with SHA256 `122297abaca8e819e653c3630a735afad66ce3e9fd9a0ca05ced19ab74ba7dc8`.

This is software regression evidence, not a research metric or evidence of model quality. The E6 experiment receipts record their own run-time package versions and source fingerprints.
