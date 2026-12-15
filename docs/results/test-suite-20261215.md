# Full software test run · 15/12/2026

- Command: `scripts/local.sh run pytest -q -p no:cacheprovider`
- Exit status: 0
- Result: **238 passed, 4 warnings in 62.12s**
- Environment: repository's local Docker CPU test runtime.

Warnings reported by pytest:

1. SciPy deprecation import in `pytorch_tabnet.multiclass_utils` (`scipy.sparse.base`).
2. TabNet warning that best-epoch weights are used automatically.
3. Two TabNet save/load parametrizations report CPU device selection.

The 238 tests include three safety tests for the Colab SIMARGL2022 runner's tar extraction and checkpoint-resume support. This run verifies the software test suite. It does not validate model generalization, explanation faithfulness, capture independence, SOC usability or production SLA.
