# Full repository test suite after NSL Core CLI audit

- Result: **409 passed, 0 skipped, 5 warnings, 49.92 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source base: `3c5591ad46cb92dcad03bd069f6d1fa9d584b6d0`.
- The full-suite working tree included the NSL CLI smoke-test receipt, package manifest/README updates, and package assertions. Its package-script/test diff had SHA-256 `88bc17cf589eb04e228e3fba3f222db22fb210e550503cf348db604567f776a8`.
- After wiring this suite receipt into the ZIP manifest, the focused package test passed **4/4** in 2.14 seconds. The resulting package-script/test diff SHA-256 is `e4c1095ab4bf58d45765fe6b886ba15386ac5c46dd697d91e9e789c3a7b28d83`.
- This suite verifies software behavior. It does not resolve capture/session independence, official CICIoMT2024 access, SOC ratings, live IDS, or SLA acceptance.
