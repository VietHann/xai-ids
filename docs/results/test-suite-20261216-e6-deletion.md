# Test suite receipt · XAI scope policy

- Command: `python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:benchmark`, CPU; Python 3.12.16, NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.5.2, LightGBM 4.7.0.
- Result: **292 passed, 4 warnings, 39.41 seconds**.
- The suite verifies TensorFlow seeding/determinism, archived E6 source fingerprints, and a regression check that the controlled generated-packet runner does not import/call TreeSHAP or emit feature-attribution results.
- Additional TensorFlow runtime smoke on `xai-ids:benchmark` (TensorFlow 2.16.2): two 16-value `tf.random.uniform` calls after `set_seed(73)` were elementwise identical.
- TabNet serialization comparisons use `rtol=1e-5, atol=1e-6` to allow small platform-level floating-point differences.
- Tested source commit: `0ad8bf2`. The tested working tree matched this commit.

This verifies software behavior only. The generated packet test is a pipeline/classifier check; it is excluded from alert-explanation evidence.
