# Core TabNet resume recheck — 2026-12-20

- Source: `451e2dc4f0d88dacd332ddddf466c53ce261b2f3` (implementation unchanged since the full packet suite receipt).
- Runtime: Docker `xai-ids:packet`, Python 3.12.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_core_resume.py tests/test_tabnet_resume.py`
- Result: **12 passed, 2 upstream warnings in 6.25 seconds**.

The focused checks cover Core stage identity, preservation/recovery of
interrupted artifacts, retaining a valid TabNet checkpoint, rejecting unsafe
or completed runs, and exact prediction/metadata parity after a simulated
two-epoch interruption against uninterrupted training. They do not prove
resume across arbitrary package or hardware changes; Core binds checkpoints to
data, recipe, source, and runtime identity and rejects mismatches.

Warnings were SciPy's upstream sparse import deprecation and TabNet's notice
that best-epoch weights are automatically restored.
