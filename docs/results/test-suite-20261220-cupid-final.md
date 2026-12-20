# Full packet suite after CUPID transfer integration

- Date: 2026-12-20.
- Tested repository commit: `6313a41a74303c0d7066742bc65c5f233218d92d`.
- Command: `XAI_IMAGE=xai-ids:packet XAI_THREADS=2 scripts/local.sh run env PYTHONPATH=/workspace:/workspace/Framework:/workspace/scripts:/workspace/.local/tools/scapy-2.8.0 pytest -q -p no:cacheprovider`.
- Result: **465 passed, 0 skipped, 19 warnings in 62.65 seconds**.
- Environment: local Docker image `xai-ids:packet`, Python 3.12, 2 vCPU, 7 GiB memory limit. Host: macOS 25.6, Intel MacBook Pro, 8 logical CPUs, 16 GiB RAM, 66 GiB free disk at audit time; Python 3.9.6 is not used for the container suite. Intel Iris Plus integrated graphics; no CUDA GPU.
- The repository was clean at test start. This full suite includes the three CUPID preflight tests plus existing unit, integration, CLI/package, provenance, resume/parity, report/orchestration, packetization and transfer receipt tests.
- Warnings are upstream Matplotlib/PyParsing and SciPy deprecations plus TabNet device/best-epoch notices.
- This verifies software behavior only; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
