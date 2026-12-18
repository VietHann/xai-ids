# Full repository test suite after NSL and CICIDS Core CLI audits

- Result: **409 passed, 0 skipped, 5 warnings, 46.79 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source base: `01529aa6892600618e274c5ba4170cf30c9c3a41`.
- The full-suite working tree included the NSL and CICIDS CLI smoke-test receipts, both reproduction runbooks and their Core source dependencies in the package, plus assertions for both outcomes. Its package-script/test diff SHA-256 was `8b9e828310db6071487853fb65a296f920ae5eff816cf06fd229fe6abb9244fc`.
- This suite verifies software behavior. It does not resolve capture/session independence, official CICIoMT2024 access, SOC ratings, live IDS, or SLA acceptance.
