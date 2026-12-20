# Full packet suite on current handoff source

- Date: 2026-12-20.
- Tested source commit: `ddbba523c47ae6b8ad98660d18864da090f65b5c`.
- Runtime: Docker image `xai-ids:packet`; Python 3.12; CPU, default 2 threads.
- Command:

  ```sh
  XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider
  ```

- Result: **465 passed, 0 skipped, 19 warnings in 92.65 seconds**.
- Warnings are dependency deprecations and expected TabNet CPU/best-weight notices. No test failed.
- Scope: complete tracked pytest suite, including CLI/package, provenance, report generation, checkpoint resume/parity, transfer receipts and packetization tests. This verifies software behavior; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
