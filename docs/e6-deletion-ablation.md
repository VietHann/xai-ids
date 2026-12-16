# E6 feature deletion against random controls

## Protocol

This extension measures how much a model score changes when groups selected by an explanation are replaced with a training-set reference. Numeric features use their training median; grouped one-hot categories use their training mode. For each real test alert and each `k ∈ {1, 3, 5}`, the top-`k` ranked groups are compared with 20 random `k`-group replacements using the same reference. The primary contrast below is the mean absolute score change for top-5 minus the mean absolute change for the random controls.

Stage 1 scores `P(Attack)`. Stage 2 scores the class selected by that model at the anchor. TreeSHAP and LIME rankings are measured in Stage 1; TabNet masks and LIME rankings are measured in Stage 2. LIME results average its three explainer seeds per anchor. Each reported value is the mean ± sample SD across the five model seeds (42–46), not a confidence interval.

## Results

| Dataset | Stage 1 TreeSHAP | Stage 1 LIME | Stage 2 masks | Stage 2 LIME |
|---|---:|---:|---:|---:|
| NSL-KDD | +0.347 ± 0.005 | +0.219 ± 0.005 | +0.450 ± 0.038 | +0.329 grouped ± 0.036; +0.465 standard ± 0.089 |
| CICIDS-2017 | +0.311 ± 0.009 | +0.070 ± 0.008 | +0.267 ± 0.078 | +0.377 ± 0.063 |
| SIMARGL2021 public v1 `LABEL` | +0.245 ± 0.071 | +0.224 ± 0.075 | — | — |

Positive values mean the selected top-5 groups changed the model score more than random groups under this feature replacement. This shows score sensitivity to the selected groups in the tested vectors. It does **not** establish that the explanations are faithful in an operational sense: replacing feature groups can create hybrid rows that are not valid network flows, and the metric has no causal interpretation.

The fixed Stage 1 gate selected 150 NSL alerts (30 per true class), 191 CICIDS alerts (30 per class except Infiltration, 11), and 90 SIMARGL alerts (30 per class). Stage 2 used the same 150 NSL and 191 CICIDS anchors. These remain previously studied test splits, not new captures or independent session holdouts. SIMARGL remains the public 2021 v1 `LABEL` source; SIMARGL2022 is not included in this denominator.

## Artifacts and reproducibility

- [Stage 1 NSL receipt](results/e6-stage1-real-neighbors-nsl.json), [CICIDS receipt](results/e6-stage1-real-neighbors-cicids.json), and [SIMARGL2021 receipt](results/e6-stage1-real-neighbors-simargl-public.json).
- [Stage 2 NSL receipt](results/e6-nsl-real-neighbors-30-per-class-multiseed.json) and [CICIDS receipt](results/e6-cicids-real-neighbors-30-per-class-multiseed.json).
- Per-seed and per-class aggregates are exported into the existing `e6-stage1-real-neighbor-*.csv` and `e6-real-neighbor-*.csv` tables by `Framework/report_research.py`.
- Runs used five model seeds, three LIME seeds, `k = 1, 3, 5`, and 20 random controls per anchor and `k`. The result JSONs bind data, model, E1 receipt, code-source hashes, and train-reference hashes. Exact source snapshots for the Colab runners are retained under `docs/source-snapshots/`.
- Colab CPU runtime versions were Python 3.13.18, NumPy 2.4.6, pandas 2.2.3, scikit-learn 1.6.1, PyTorch 2.14.1+cpu, pytorch-tabnet 4.1.0, and LIME 0.2.0.1. NumPy/scikit-learn differ from the repository's pinned Core versions. The unchanged E6 fidelity aggregates reproduced the prior receipts with a maximum difference below `6.5e-8`; SIMARGL refits passed the exact E1 threshold/metric/support parity checks. The runtime versions are recorded in each receipt.

No SOC judgment, new-capture validation, flow-valid perturbation guarantee, or production/SLA claim is established by this extension.
