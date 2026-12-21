# Final source archive verification

- Source archive: `xai-ids-source-2026-12-21-f81df8a.zip`.
- Archive SHA-256: `6b26da9bb02c9b6f4610bb78de92a03df2a5a03b06725efd027e390f92305863`.
- Full suite on the exact extracted archive: **472 passed, 1 skipped, 19 warnings in 155.25 seconds**.
- Package-focused suite on the exact archive: **4 passed in 6.16 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`, which requires prepared SIMARGL local-only data excluded from source ZIP. The full suite runs on CPU in Docker with Python 3.12.
- Scope: source-only software regression. This does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility, or live SLA.
