# Full packet suite on current handoff source

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Commit under test: `04fb483` (`fix: reconcile E5 LIME grouped receipt tables`). This full suite rerun was performed against the committed source snapshot.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **473 passed, 0 skipped, 19 warnings in 121.94 seconds** (latest complete checkout recheck below).
- Warning sources: Matplotlib/PyParsing and pytorch-tabnet/SciPy deprecations, plus expected TabNet CPU and best-weights notices. No test failed.
- Scope: complete pytest suite on the full local checkout (where the optional prepared SIMARGL artifact is present), including E3 manifest/marker checks, incomplete-output preservation, TabNet checkpoint-dir wiring, report regeneration and E5 Stage 1 LIME table reconciliation against all current grouped receipts, E3/E2 five-seed report checks, CLI/package, provenance, checkpoint resume/parity, transfer receipts, packetization, and handoff receipt inclusion. This verifies software behavior; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.

## Initial full run on the same code snapshot

- The first full run on code commit `04fb483`, before the Actions receipt was added to package inventory, passed **473 tests, skipped 0, had 19 warnings in 78.18 seconds**. The result was reproduced in the later checkout recheck; no model or training code changed.

## Full checkout recheck after GitHub Actions audit receipt

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Change under test: added `docs/results/github-actions-local-only-recheck-20261221.md` to the result-package inventory and updated the P0–P8 audit reference. No model or training code changed.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **473 passed, 0 skipped, 19 warnings in 121.94 seconds**.
- Scope: complete pytest suite on the local checkout, including the package builder with the new read-only Actions receipt. Warnings remain dependency deprecations and expected TabNet CPU/best-weights notices. Software checks do not establish dataset independence, model quality, explanation faithfulness, SOC utility or live SLA.

## Latest extracted handoff source archive recheck

- Source ZIP SHA-256 `f0af196ebd3b14dd5f8d46a322d14f1ad4d7837682f60266f351691d1d3a8ea8`, snapshot commit `c8b5e1d`.
- Full suite after extraction: **472 passed, 1 skipped, 19 warnings in 142.66 seconds**; the only skip requires a prepared SIMARGL artifact intentionally excluded from the source-only ZIP.
- Package suite after extraction: **4 passed in 6.36 seconds**.
- See the dedicated [source archive receipt](test-suite-source-archive-20261221.md). These checks cover the exact source ZIP SHA above; they do not replace the full local checkout run recorded above.

Earlier source snapshot `9f04a09` also passed the full suite; see the source archive receipt.

## Latest full checkout run after three-benchmark E2E updates

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Commit under test: `d3204af` (`docs: correct final E2E receipt dates`).
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **473 passed, 0 skipped, 19 warnings in 102.67 seconds**.
- Warnings: existing Matplotlib/PyParsing and SciPy deprecations plus TabNet best-weights and CPU notices.
- Scope: complete checkout pytest suite, including all package receipt inventory/regression checks and the current three-benchmark E2E receipt. It verifies software behavior; it does not establish independent holdout validity, model quality, explanation faithfulness, SOC utility, or live SLA.
