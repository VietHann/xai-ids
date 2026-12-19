# Full packet suite rerun: 20/12/2026 (repackaging changes)

- Result: **448 passed, 0 skipped, 19 warnings in 56.30s**
- Source commit: `a541b93835c0808de1a65538523f6a549e39b0c4`
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU, 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Scope: full packet test suite after dated delivery-archive naming and handoff corrections, including project CLI/package, model resume, data/provenance guards, reporting/orchestration, packetization, CTU transfer, IoMT v4 scoring guard, and package inventory tests.
- Warnings: dependency deprecations from Matplotlib/PyParsing/SciPy and expected TabNet CPU/best-weight notices; no test failures.

This verifies the software tree at the source commit above. It does not establish research validity, independent capture/session generalization, XAI faithfulness, SOC utility, or production SLA.
