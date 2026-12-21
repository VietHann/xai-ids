# Receipt: research package suite on current handoff

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Code base: `4abaa0c` (current-receipt inclusion assertions added to package builder and tests); packaging-script SHA-256: `e67bcf9625c42795ce4d121f8856985bc2a221de447d0555ca4109e5aabbb7ed`; package-test SHA-256: `ba1c70bdfb12908e72b6dd3f77329ca9b5c4d623ad88fb944aebd182c59341de`
- Container image: `xai-ids:packet`, image ID `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 5.11s** on the 27-page thesis PDF, E3 runner/tests, citation audit, current local-runtime recheck, and IoT-PRISM v1.3 feature-preflight receipts.
- Scope: result-package construction, automatic inclusion and hash verification of both PTIT review PDFs, including the framed covers and embedded official logo, E3 preparation runner/marker tests/runbook, archive CRC/member manifest verification, deterministic rebuild and CLI argument handling. The source inventory includes the PTIT exporter, pinned documentation dependencies, thesis extract, current full-suite/export receipts, Markdown local-link audit receipt, IoT-PRISM preflight report and JSON receipt, local runtime and Colab status rechecks, local PCAP hash recheck, official CICIoMT2024 form and Kaggle feature rechecks, CICIoT2023 official access recheck, and CIC-DDoS2019 official/mirror access audit. This targeted suite is not a rerun of the full 470-test suite.
- Captured output: `.... [100%]` / `4 passed in 5.11s`.
- Recheck from the extracted source archive at commit `9f04a09` (ZIP SHA-256 `f5ce5b13135fb5781015f4221a2eb4a6a0cf11a9658ed0c901ce271b9f589e1b`): the package suite passed **4/4 in 5.65s** in `xai-ids:packet`.

## Current handoff recheck

- Full checkout suite on code commit `04fb483`: **473 passed, 0 skipped, 19 warnings in 78.18s** ([receipt](test-suite-20261221-current-head.md)).
- Extracted source snapshot at `858a432`: **472 passed, 1 skipped, 19 warnings in 70.32s**; the package suite passed **4/4 in 4.24s** ([source archive receipt](test-suite-source-archive-20261221.md)). The skip is the verifier for a prepared SIMARGL artifact that is local-only.
- Final source snapshot `84b5d94` changes documentation only after that full-suite run. Its exact extracted archive passed this package suite **4/4 in 7.94s**.

## Latest source archive

- Commit `c8b5e1d`, source ZIP SHA-256 `f0af196ebd3b14dd5f8d46a322d14f1ad4d7837682f60266f351691d1d3a8ea8`: extracted full suite **472 passed, 1 skipped, 19 warnings in 142.66s** and package suite **4 passed in 6.36s**. The skipped verifier requires prepared SIMARGL data excluded from the source-only ZIP.

## Host recheck and current source archive, 21/12/2026

- Runtime recheck: macOS host remains Intel CPU-only for this workload; current disk snapshot is 60 GiB available. Project jobs use the existing Docker Linux/amd64 runtime (2 CPUs, 7 GiB job limit). Full hardware evidence is in [local runtime receipt](local-runtime-recheck-20261221.md); machine serial/UUID are excluded.
- Current source commit: `5772f4d` (`docs: refresh local host runtime audit`). The extracted source archive's research-package suite passed **4/4 in 23.54s** using `xai-ids:packet`. The same suite passed on the checkout **4/4 in 20.53s**. These targeted checks cover package construction, required report inventory, original-document hashes, ZIP integrity and deterministic packaging; they are not a full-suite rerun.

## Current P8 review export recheck, 21/12/2026

- The thesis Markdown and extract were updated to distinguish the earlier full suite on code commit `04fb483` (78.18s) from the later full-checkout recheck (121.94s). The review PDF was regenerated from those Markdown files: draft **28 pages**, extract **4 pages** (3 content pages). PDFKit extracted the current suite value from both files.
- All pages were rendered at approximately 2× and the complete contact sheets inspected; updated draft pages 10 and 24 and extract page 4 were also inspected individually. Both PDFs remain review copies: unsigned declaration and no academic/formal approval.
- Package test on the refreshed PDFs: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py` → **4 passed in 8.17s**.

## Cross-document consistency recheck

- Updated the handoff, acceptance checklist, completion audit, local runtime, local research checklist, project status and research summaries so current-suite statements distinguish the 78.18s run on code commit `04fb483` from the later 121.94s full-checkout recheck. Historical receipts remain unchanged.
- Re-exported review PDFs: draft **28 pages**, extract **4 pages**; output hashes and visual verification are recorded in [the thesis export receipt](thesis-export-20261221.md).
- `git diff --check` passed. After normalizing the latest suite receipt used by the package README, package tests on the refreshed checkout passed **4/4 in 7.41s** using `xai-ids:packet`; the generated README reports the 121.94s full-checkout recheck.
