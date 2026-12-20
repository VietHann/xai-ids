# Package tests on current handoff commit

- Date: 2026-12-20
- Commit: `0c62071` (`0c620717cf8db43819d7a134ef2ba06f369900e0`)
- Runtime: Docker `xai-ids:packet`, Python 3.12, 2 CPU threads
- Command:

  ```sh
  XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run env \
    PYTHONPATH=/workspace:/workspace/Framework:/workspace/scripts:/workspace/.local/tools/scapy-2.8.0 \
    pytest -q -p no:cacheprovider tests/test_research_package.py
  ```

- Result: **4 passed in 4.08 seconds**.
- Scope: research-results package construction, manifest and source handoff
  content checks, including the current tracked result files. This targeted
  run does not replace the full packet suite receipt at commit `6313a41`
  ([465 passed](test-suite-20261220-cupid-final.md)); the intervening commits
  changed documentation and handoff receipts only.
