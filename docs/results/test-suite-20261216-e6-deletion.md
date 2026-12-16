# Test suite receipt · XAI scope and package provenance

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:benchmark`, CPU; Python 3.12.16, NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.5.2, LightGBM 4.7.0.
- Result: **293 passed, 4 warnings, 36.81 seconds**.
- Tested source commit: `8c16308` (`Validate results bundle report provenance`).
- The suite verifies TensorFlow seeding/determinism, archived E6 source fingerprints, generated-packet XAI exclusion, deterministic results packaging, and rejection of a stale report-source commit.
- Additional TensorFlow runtime smoke on `xai-ids:benchmark` (TensorFlow 2.16.2): two 16-value `tf.random.uniform` calls after `set_seed(73)` were elementwise identical.
- TabNet serialization comparisons use `rtol=1e-5, atol=1e-6` to allow small platform-level floating-point differences.
- Warnings are the existing SciPy sparse-import deprecation and TabNet best-weight/device notices.

This verifies software behavior only. Generated packets remain a pipeline/classifier check, not alert-explanation evidence. The research results and their acceptance limits remain unchanged.
