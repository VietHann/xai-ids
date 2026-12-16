# Historical test receipt: full suite after reproducible results packaging

- Date: 2026-12-16
- Source commit: `f0dc2708d5ffd22bad45f51e619f1a13ad386ca1`
- Container image: `xai-ids:benchmark` (Python 3.12)
- Command: `XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **269 passed, 4 warnings, 47.10 seconds**.

The full repository suite passed after adding the deterministic report-bundle
builder. The warnings are the existing SciPy sparse import deprecation and
PyTorch TabNet best-weight/device notices. The packaging script separately
verified the expected 21 CSV, 11 PNG and 1 SVG, archive CRC, every member
SHA-256, and identical ZIP hash across consecutive builds.

This receipt validates software behavior. It does not change the research
results or establish capture-independent performance, SOC utility, flow-valid
perturbations, or an operational SLA.

Superseded as the latest suite receipt by [the class-ID audit receipt](test-suite-20261216-class-id-audit.md).
