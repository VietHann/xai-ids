# Final source archive verification

- Source commit: `d1675f6` (`docs: verify current research report regeneration`).
- Source archive: `xai-ids-source-2026-12-21-d1675f6.zip`.
- Archive SHA-256: `629e2c9e809e10089da31bf4ed3a74dbe7c5d5f4668a29efe87d8a9f5a9613d4`.
- Full suite on the exact extracted archive: **472 passed, 1 skipped, 19 warnings in 70.56 seconds**.
- Package-focused suite on the exact archive: **4 passed in 5.36 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`, which requires prepared SIMARGL local-only data excluded from source ZIP. The full suite runs on CPU in Docker with Python 3.12.
- The local checkout at code commit `be8f26b` separately ran **473 passed, 0 skipped, 19 warnings in 76.87 seconds** because the prepared SIMARGL artifact was available. The supplemental strict-forward result did not change the primary E1 denominator.
- Scope: source-only software regression. This does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility, or live SLA.
