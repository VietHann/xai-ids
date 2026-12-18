# Full repository test suite after Core CLI audits

- Result: **409 passed, 0 skipped, 5 warnings, 54.12 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source base: `01529aa6892600618e274c5ba4170cf30c9c3a41`.
- The full-suite working tree included NSL, CICIDS-2017 and SIMARGL2021 `LABEL` CLI smoke-test receipts, reproduction runbooks and Core source dependencies in the package, plus assertions for all three outcomes. Its package-script/test diff SHA-256 was `267484783ae16520085d8dbbbfd608bf6087267ecb54735514155342f5ac75ba`.
- This suite verifies software behavior. It does not resolve capture/session independence, official CICIoMT2024 access, SOC ratings, live IDS, or SLA acceptance.
