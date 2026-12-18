# Local E1–E6 orchestration plan audit

- Date: 2026-12-18
- Repository commit at audit: `642dcdc` (`Align handoff status with verified suite`)
- Mode: `--plan-only`; no model training, test scoring, or output writes were performed.
- Inputs checked present: prepared NSL-KDD and CICIDS-2017 seed-42 splits, original NSL test file, CICIDS raw-feature directory, and Core bundles for seeds 42–46 on both datasets.
- Command plan: 49 jobs across the NSL-KDD/CICIDS-2017 E1–E6 chain.

| Stage | Planned commands | Scope |
|---|---:|---|
| E1 | 1 | Matrix command for the two prepared datasets; five seeds are scheduled by the runner. |
| E2 | 1 | Matched-budget matrix for NSL-KDD and CICIDS-2017. |
| E3 | 31 | One preparation command and 30 dataset × seed × model-system evaluations. |
| E4 | 10 | Two datasets × five seeds. |
| E5 | 2 | Full Stage 1 alert census for the two datasets. |
| E6 | 4 | Stage 1 and Stage 2 real-neighbor jobs for both datasets, bound to the checked Core bundles. |

SIMARGL was excluded from this dry-run. The available primary E1 prepared
split uses archive-wide label curation before splitting; it must not be
scheduled as a leakage-free rerun. The separate grouped-vector sensitivity
has its own input, protocol, and receipts. This plan audit checks command
construction only; it is not evidence that the 49 commands were run as one
orchestrated execution or that their scientific outputs changed.
