# Test receipt: full suite after class-ID audit

- Date: 2026-12-16
- Source commit: `e9a8df6feb7a6019de0e593e707edf63fd5eec56`
- Container image: `xai-ids:benchmark` (Python 3.12)
- Command: `XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **272 passed, 4 warnings, 44.97 seconds**.

This full suite includes tests that verify NSL attack-to-class IDs and capped
oversampling targets are derived from class names, and that the SHAP CLI's
default class follows metadata order while skipping the normal class. It also
verifies published E6 source fingerprints against the committed pre-change
`All_models.py` snapshot; historical receipts remain auditable.

The main research results package includes this receipt. Its tables and figures
are unchanged by the class-ID fix because the published runs used the original
class order and the same effective IDs.

The four warnings are the existing SciPy sparse import deprecation and
PyTorch TabNet best-weight/device notices. This is software evidence, not a
research metric or acceptance of independent-capture performance, SOC utility,
flow-valid perturbations, or an operational SLA.
