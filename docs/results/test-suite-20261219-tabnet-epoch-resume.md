# Full regression receipt: TabNet epoch checkpoint/resume

- Source base: `2f53b91` (`Finalize research bundle handoff note`), plus the working tree changes in this receipt.
- Container image: `xai-ids:packet`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **398 passed, 0 skipped, 5 warnings in 55.41 seconds**.
- CICIDS capture-day checkpoint verifier/package regressions: **9 passed in 2.23 seconds**; it confirms identity/data/source hash checks and preserves the partial 58/140 status.
- Focused Stage 2/E2 checks: **34 passed**; these include simulated interruption after two epochs, exact probability parity against uninterrupted TabNet training, checkpoint identity rejection on changed data/seed, Stage 2 routing to resumable fit, E2 command wiring, and preservation of checkpoints while partial output is archived.
- Historical E5/E6 report checks: **11 passed** after adding the exact source snapshot `tabnet_model-2ae7adc.py` for the wrapper version recorded by existing receipts. This preserves independent verification of those published results while the current wrapper evolves.
- Warnings: upstream SciPy sparse import deprecation, two TabNet best-weight notices, and two CPU device notices.

The resume test uses a small deterministic CPU fixture. It verifies model
probabilities and training metadata match the uninterrupted run exactly for the
tested recipe. It is not a rerun of the published E2 research matrix or a claim
that every hardware/runtime combination is bitwise deterministic.
