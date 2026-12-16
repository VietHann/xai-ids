# Test receipt: metadata-based class ID audit

- Date: 2026-12-16
- Source commit: `9094650`
- Container image: `xai-ids:benchmark` (Python 3.12)
- Command: `XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **274 passed, 4 warnings, 55.90 seconds**.

This full suite includes tests that verify NSL attack-to-class IDs and capped
oversampling targets are derived from class names, and that SHAP CLI and plot
defaults select a non-normal class from metadata order. Explicit class IDs are
range-checked. The plot selection helper is shared with a lightweight module,
so its tests do not import SHAP. This suite also verifies published E6 source
fingerprints against the committed pre-change `All_models.py` snapshots;
historical receipts remain auditable.

The main research results package includes this receipt. Its tables and figures
are unchanged by the class-ID fix because the published runs used the original
class order and the same effective IDs.

The four warnings are the existing SciPy sparse import deprecation and
PyTorch TabNet best-weight/device notices. This is software evidence, not a
research metric or acceptance of independent-capture performance, SOC utility,
flow-valid perturbations, or an operational SLA.
