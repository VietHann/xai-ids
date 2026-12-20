# Package tests on current handoff commit

- Date: 2026-12-20
- Commit under test: `91ba2c1`
- Runtime: Docker `xai-ids:packet`, Python 3.12, CPU, 2 threads
- Command:

  ```sh
  XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run env \
    PYTHONPATH=/workspace:/workspace/Framework:/workspace/scripts:/workspace/.local/tools/scapy-2.8.0 \
    pytest -q -p no:cacheprovider tests/test_research_package.py
  ```

- Result: **4 passed in 3.47 seconds**.
- Scope: research-results package construction, manifest and source-handoff
  checks, including extraction of the latest full-suite result and commit for
  the generated README. The full packet suite was run on `9ff215a`; this
  targeted run covers the later package/receipt changes.
