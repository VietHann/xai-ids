# Final source archive verification

- Source commit: `aee8f49` (documentation follow-up to tested code commit `be8f26b`).
- Source archive: `xai-ids-source-2026-12-21-aee8f49.zip`.
- Archive SHA-256: `8aac06066b4e25371648e99074f070aeca0e61a00cf200ae3cca9b8e06d3bdf5`.
- Full suite on the exact extracted archive: **472 passed, 1 skipped, 19 warnings in 67.00 seconds**.
- Package-focused suite on the exact archive: **4 passed in 4.94 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`, which requires prepared SIMARGL local-only data excluded from source ZIP. The full suite runs on CPU in Docker with Python 3.12.
- The local checkout at code commit `be8f26b` separately ran **473 passed, 0 skipped, 19 warnings in 76.87 seconds** because the prepared SIMARGL artifact was available. The supplemental strict-forward result did not change the primary E1 denominator.
- Scope: source-only software regression. This does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility, or live SLA.
