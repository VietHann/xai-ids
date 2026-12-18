# Final full suite after grouped E6 report audit

- Result: **362 passed, 0 skipped, 4 warnings, 69.48 seconds**.
- Commit under test: `b9a483b` (`Package complete grouped E6 report audit`).
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker context `kiri`, `xai-ids:packet`, Python 3.12.16, CPU, 2 vCPU and 7 GiB memory limit; Scapy 2.8.0 installed.
- The four warnings are the existing SciPy deprecation, TabNet best-weights notice, and two CPU-device notices.
- This run includes the report-package tests updated to require the final audit receipt, the v8 aggregate default, and the grouped-vector SIMARGL manifest guard.

The report generator audit and output inventory are recorded separately in
[`report-generator-audit-20261218.md`](report-generator-audit-20261218.md).
