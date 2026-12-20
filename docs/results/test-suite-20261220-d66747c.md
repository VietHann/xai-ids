# Full packet suite on current source commit

- Date: 2026-12-20
- Commit under test: `d66747cc66d12d2d5deca96c93ff5956930ab88a`
- Runtime: Docker image `xai-ids:packet`; Python 3.12; CPU, 2 threads
- Command:

  ```sh
  XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run env \
    PYTHONPATH=/workspace:/workspace/Framework:/workspace/scripts:/workspace/.local/tools/scapy-2.8.0 \
    pytest -q -p no:cacheprovider
  ```

- Result: **465 passed, 0 skipped, 19 warnings in 54.86 seconds**.
- Warnings are dependency deprecations and expected TabNet CPU/best-weight
  notices. No test failed.
- Scope: complete tracked pytest suite on this commit. This verifies software
  contracts, runners, CLI, packaging, resume, reports and packetization tests;
  it does not establish model quality or research validity.
