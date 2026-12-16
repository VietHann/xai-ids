# Thesis Plan: Explainable AI for Alert Interpretation in a Two-Stage NIDS

**Thesis title:** *Research and Application of Explainable AI (xAI) for Alert Interpretation in Network Intrusion Detection*

**Target architecture**

| Component | Role |
|---|---|
| **Stage 1: LightGBM** (binary) | Filters traffic into normal vs attack. Every record flagged as an attack becomes an **alert**. |
| **Stage 2: TabNet** (multi-class) | Assigns an attack type to each alert. Trained on attack records only, with **k-Means SMOTE** on its training split. |
| **Explanations** | **SHAP** and **LIME** for both stages, plus **TabNet's built-in feature masks** for Stage 2. Every alert gets an explanation bundle covering both stages. |

Reference papers:
- **[A] XAI-IDS:** Arreche, Guntur, Abdallah, *XAI-IDS: Toward Proposing an Explainable AI Framework for Enhancing Network IDS*, Applied Sciences 14(10):4170, 2024. (`docs/XAI-IDS.pdf`, basis of the current code)
- **[B] XI2S-IDS:** Mahmoud, Youssef, Abdel-Hamid, *XI2S-IDS: An Explainable Intelligent 2-Stage Intrusion Detection System*, Future Internet 17(1):25, 2025. (`docs/XI2S-IDS.pdf`)

---

## 1. What each paper contributes

### 1.1 XAI-IDS [A]: the explanation framework (already in the repository)

| Aspect | XAI-IDS |
|---|---|
| Goal | End-to-end XAI pipeline: benchmark black-box models, then explain them globally and locally |
| Datasets | RoEduNet-SIMARGL2021 (3 classes), CICIDS-2017 (7 grouped classes), NSL-KDD (5 classes) |
| Models | 7 single-stage multi-class models: ADA, DNN, LightGBM, SVM, MLP, RF, KNN |
| Features | Top 15 (information gain / K-best from prior work) vs all features |
| Metrics | Acc, Prec, Rec, F1, BAcc, MCC, AUC-ROC; per-attack accuracy |
| XAI | SHAP global (summary / beeswarm), SHAP local (waterfall), LIME local; top features per model, per attack type and across models; explanation runtime |
| Taken into the thesis | Datasets, SHAP + LIME methodology, per-attack-type feature analysis, feature descriptions (its Tables 1–3) for readable alert summaries |

The repo already goes beyond the paper: leak-free preprocessing, a validation split, multiple seeds with mean ± std, and SHAP in probability space with an additivity check (commits `0052a96`–`7f0df4d`).

### 1.2 XI2S-IDS [B]: the two-stage architecture

| Aspect | XI2S-IDS |
|---|---|
| Idea | **Stage 1** binary normal vs attack, then **Stage 2** attack-type classifier **trained only on attack records** |
| Stage 1 | 8 ML models compared; **LightGBM** chosen (lowest FNR, fast) |
| Stage 2 | BiLSTM and CNN-BiLSTM, with and without plain SMOTE; BiLSTM + SMOTE chosen |
| XAI | Global SHAP for Stage 1 only |
| Primary metric | **FNR** (missed attacks), per-class FNR for rare attacks |
| Headline result | Large FNR drop on rare classes (e.g. CICIDS Heartbleed 100 % → 20 %, Infiltration 100 % → 33 %) |
| Taken into the thesis | Two-stage design, LightGBM for Stage 1, attack-only Stage 2 with oversampling, FNR-first evaluation |

### 1.3 Where this thesis differs from both papers

| Aspect | [A] | [B] | This thesis |
|---|---|---|---|
| Architecture | Single-stage | Two-stage | Two-stage |
| Stage 2 model | — | BiLSTM | **TabNet** (designed for tabular data, explains itself) |
| Imbalance handling | None | Plain SMOTE | **k-Means SMOTE** (Stage 2 only), with fallback for tiny classes |
| What is explained | Models | Stage 1 model, globally | **Each alert, at both stages** |
| Explanation methods | SHAP, LIME | SHAP | SHAP, LIME, **TabNet masks** |
| Explanation quality measured | Runtime only | No | **Faithfulness, agreement, stability, runtime** |
| Evaluation | One run | One run | 5 seeds, mean ± std, leak-free |

---

## 2. Critical evaluation of XI2S-IDS (what not to copy)

| # | Issue in [B] | Consequence | What this thesis does instead |
|---|---|---|---|
| W1 | Single run, no seeds or variance | Rare-class gains (e.g. Infiltration: 11 test rows in our split) may be noise | 5 seeds, mean ± std, class sizes next to rare-class metrics |
| W2 | SMOTE placement and Optuna objective unspecified (possible use of test data) | Possibly optimistic results | Oversampling on the **Stage 2 training split only**; all tuning and thresholds on **validation** |
| W3 | Algorithm 1 uses hard-coded index shifts (`p ≥ 6 → p+1`, `−1 → 6`) | Wrong labels if class order changes | Explicit label maps read from `meta.json` |
| W4 | Error propagation between stages not analysed | End-to-end numbers mix two error sources | Stage 2 evaluated both on true attacks ("oracle") and end-to-end; errors broken down by stage |
| W5 | BiLSTM treats an arbitrary column order as a sequence | Architecture choice weakly justified for tabular data | TabNet, which is designed for tabular data |
| W6 | Stage 2 not explained; no local explanations | "Explainable" covers half the pipeline | Explanation bundle per alert covering both stages |
| W7 | Inconsistent tables (e.g. CICIDS *DoS Hulk* 1-stage recall 0.00 with F1 0.98) | Exact numbers unreliable | Cite trends, not exact values; produce our own baseline |
| W8 | 1-stage baseline is only the same BiLSTM | No comparison with strong single-stage models | Compare with the 7 single-stage models of [A] |
| W9 | StandardScaler + 80/20 split, not comparable with [A] | — | Keep the repo's leak-free splits; state the difference in the thesis |

---

## 3. Research questions

| RQ | Question | Answered by |
|---|---|---|
| **RQ1** | Does the two-stage design (LightGBM filter → TabNet) lower the miss rate (FNR) on rare attacks compared with single-stage models? | E3 |
| **RQ2** | Does k-Means SMOTE improve TabNet on rare attack types compared with plain SMOTE and no oversampling? | E2 |
| **RQ3** | Can every alert get an explanation at both stages fast enough for an analyst to use in practice? | E5 |
| **RQ4** | How faithful and stable are SHAP, LIME and TabNet's masks, and do they agree, per attack type? | E6 |
| **RQ5** | Which features explain each attack type, and do they match the per-attack features reported in [A]? | E6 |

---

## 4. Target design

```
                 ┌────────────────────────┐  normal ──────────────────────────────► Normal (no alert)
 flow x ────────►│ Stage 1: LightGBM      │
                 │ binary, class weights  │  attack ──► ALERT ──► ┌────────────────────────┐ ─► attack type
                 └────────────────────────┘                       │ Stage 2: TabNet        │
                    │ TreeSHAP (local+global), LIME               │ attack-only training,  │
                    ▼                                             │ k-Means SMOTE          │
               "why was this flagged?"                            └────────────────────────┘
                                                                     │ TabNet masks, LIME, SHAP
                                                                     ▼
                                                              "why this attack type?"
                          └──────────────── alert explanation bundle (JSON + HTML) ───────────────┘
```

### 4.1 Stage 1: LightGBM filter
- Binary labels (normal = 0, attack = 1); the binary label files already exist for every dataset.
- Imbalance handled with **class weights**, not resampling: about 1 M rows in some datasets, and LightGBM already handles imbalance well with weights.
- Early stopping on validation. Decision threshold chosen on validation to favour recall (low FNR) under a maximum false-alarm rate (`--max-fpr`).
- The choice of LightGBM is **confirmed in E1** against the 7 existing models on the binary task, so the thesis can justify it rather than inherit it from [B].

### 4.2 Stage 2: TabNet attack-type classifier
- Trained on `train[y ≠ normal]`; early stopping on `val[y ≠ normal]`.
- Library: `pytorch-tabnet` 4.1.0 (latest release, 2023) on PyTorch. Pin a `torch` version known to work with it.
- Main hyperparameters tuned on validation only: `n_d`, `n_a`, `n_steps`, `gamma`, `lambda_sparse`, batch size, virtual batch size.
- Wrapped behind the same `fit` / `predict_proba` interface as the existing models, so the SHAP/LIME code works unchanged.
- **Baseline for comparison only:** LightGBM multi-class on the same attack-only data (cheap). Optionally BiLSTM, for a direct comparison with [B]. This baseline is needed to justify choosing TabNet.

### 4.3 Imbalance handling in Stage 2: k-Means SMOTE
- `imblearn.over_sampling.KMeansSMOTE` (`imbalanced-learn` is already a dependency), applied **only to the Stage 2 training split**.
- It clusters the data first and creates synthetic rows only in clusters where the rare class is dense, which avoids synthetic rows that overlap other classes.
- **Known failure on tiny classes:** it stops with "No clusters found with sufficient samples" when a class is too small (CICIDS Infiltration has 22 training rows). Mitigation:
  1. tune the number of clusters, `cluster_balance_threshold` and `k_neighbors` on validation;
  2. per class, fall back to plain SMOTE with `k_neighbors = min(5, n − 1)`, and to random oversampling when a class has fewer than 2 rows;
  3. log which method was used for each class in `metrics.json`.
- Compared in E2: **none vs SMOTE vs k-Means SMOTE**.

### 4.4 Explanations

| | Stage 1 (LightGBM) | Stage 2 (TabNet) |
|---|---|---|
| **Per alert** | TreeSHAP (exact, milliseconds), LIME | TabNet masks (instant), LIME |
| **Global** | SHAP summary and beeswarm plots | SHAP per attack type; masks averaged over alerts of each type |
| **Offline quality check** | Deletion test, stability | KernelSHAP on a sample (too slow per alert); agreement between SHAP, LIME and masks |

**Rule: explanations only ever use real data.** k-Means SMOTE rows are used to train TabNet and nothing else. SHAP background data and LIME sampling statistics come from real (non-resampled) training rows, and every explained alert is a real test row.

### 4.5 Alert explanation bundle
For every alert (a record Stage 1 flags as an attack):

| Field | Content |
|---|---|
| `alert_id`, `row_index` | Which test record |
| `stage1` | P(attack), threshold, top-k features with SHAP values and actual feature values, LIME weights |
| `stage2` | Predicted attack type, class probabilities, top-k features from TabNet masks, LIME weights |
| `confidence_flag` | `low_stage2_confidence` when Stage 2's top probability is below a validation-tuned cut-off: a possible false alarm |
| `summary` | One readable sentence built from the top features and the feature descriptions in Tables 1–3 of [A], e.g. "Flagged mainly because of high *Bwd Packet Length Std* and low *Init_Win_bytes_backward*; classified as DoS (0.94)." |
| `true_label` | For evaluation only |

Outputs: one JSON file per alert batch, plus an HTML report for a sample of alerts (correct detections, rare classes, false alarms, misclassifications). This is what an analyst would read.

### 4.6 False alarms
Every normal record that Stage 1 wrongly flags reaches Stage 2, which cannot answer "normal". It will give the false alarm an attack type and a convincing-looking explanation, which is a real risk for alert interpretation. The thesis therefore:
- measures how many alerts are false alarms and what attack type Stage 2 gives them;
- tests the `low_stage2_confidence` flag as a false-alarm warning (precision and recall of the flag against true false alarms);
- reports an error breakdown: missed by Stage 1 / false alarm from Stage 1 / wrong type from Stage 2.

### 4.7 Leak-free protocol
1. Reuse the existing train/val/test splits (same seeds) for every experiment, so single-stage and two-stage results are directly comparable.
2. Stage 1: train on `train` with binary labels; early stopping and threshold on `val`.
3. Stage 2: train on `train[y ≠ normal]` + k-Means SMOTE on this subset only; early stopping and hyperparameters on `val[y ≠ normal]`.
4. End-to-end: `test` → Stage 1 → Stage 2. Report **oracle** and **end-to-end** separately.
5. Nothing is fitted, tuned or thresholded on `test`.

---

## 5. Fit with the current repository

**Reused as-is:** leak-free preprocessing for all three datasets, train/val/test splits, multi-seed runner and output layout, SHAP/LIME module (`Framework/Shap_Lime.py`), results CSV and summaries.

**Findings that shape the plan:**
- **Label 0 is the normal class in all three datasets**, and `Y_*_bin.pkl` already exist, so Stage 1 needs no new preprocessing.
- `Framework/All_models.py` uses a module-global `CLASS_NAMES` inside `build_and_train_model` and `evaluate_predictions`. These must take `class_names` / `n_classes` as arguments.
- **Attack classes are very small after de-duplication** (training split, `top` features):

  | Dataset | Attack classes in training split |
  |---|---|
  | CICIDS-2017 | DoS/DDoS 44,037 · PortScan 1,342 · Bot 471 · Brute Force 424 · Web Attack 83 · Infiltration 22 |
  | SIMARGL2021 | DoS 4,606 · Port Scanning 118 (against 1.23 M Normal) |
  | NSL-KDD | DoS 41,334 · Probe 10,490 · R2L 5,000\* · U2R 2,000\* |

  \* NSL-KDD training is currently oversampled (`--oversample capped`; U2R really has 52 rows). Regenerate it without oversampling for the two-stage experiments, so that k-Means SMOTE is the only resampling.
- SHAP for LightGBM currently uses KernelExplainer. Stage 1 needs a TreeExplainer path to be fast enough per alert.
- PyTorch is not installed (TensorFlow is). TabNet adds `torch` + `pytorch-tabnet` (about 1 GB). Disk now has about 23 GB free.
- The `Xplique/` notebooks are TensorFlow-based and cannot wrap TabNet; explanation-quality metrics are implemented directly.

**Dataset roles:**

| Dataset | Role |
|---|---|
| **NSL-KDD** | Main. 4 attack types incl. rare U2R/R2L; KDDTest+ contains attack variants not seen in training |
| **CICIDS-2017** | Main. 6 grouped attack types (or 14 fine-grained; see open decision) with very rare classes |
| **SIMARGL2021** | Stage 1 and alert explanations only: just 2 attack types, so Stage 2 is trivial. Optionally add its 571-row Malware class (`--include-malware`) |

**Scope trimmed:**
- `Xplique/` and the IGTD table-to-image notebooks: appendix or dropped; they do not serve alert interpretation.
- The 7-model benchmark from [A] becomes Stage 1 model selection (E1) and the single-stage comparison (E3), not the main result.

---

## 6. Code changes

| File | Change |
|---|---|
| `Framework/All_models.py` | Refactor: `build_and_train_model(..., n_classes)`, `evaluate_predictions(..., class_names)`; add binary FNR/FPR and **per-class FNR / recall / support** to `metrics.json`. Single-stage results must not change. |
| `Framework/tabnet_model.py` *(new)* | TabNet wrapper with `fit` / `predict_proba` / `explain_masks`; early stopping on validation; save/load as zip; class weights |
| `Framework/prep_utils.py` | `resample_attacks(X, y, method={none,smote,kmeans_smote}, seed)` with per-class fallback (Section 4.3) and a log of the method used per class |
| `Framework/two_stage.py` *(new)* | `TwoStageIDS`: `fit`, `predict`, composed `predict_proba` (`P(normal)=p0`, `P(attack k)=(1−p0)·q_k`), label maps, Stage 1 threshold, oracle + end-to-end + single-stage baseline evaluation, error breakdown; CLI runner |
| `Framework/Shap_Lime.py` | TreeExplainer path for LightGBM; arbitrary `class_names`; SHAP background from real rows only |
| `Framework/alert_explainer.py` *(new)* | Builds the alert explanation bundle (Section 4.5): JSON per batch, HTML report for a sample, readable summary from the feature descriptions |
| `Framework/xai_metrics.py` *(new)* | Deletion-based faithfulness, top-k agreement (Jaccard, rank correlation), stability across seeds and small perturbations, per-alert explanation time |
| `CICIDS-2017/cicids_preprocessing.py` | `--labels {grouped,fine}`; write `meta.json["normal_class"]` |
| `Framework/NSL_preprossing.py`, `RoEduNet-SIMARGL2021/simargl_preprocessing.py` | Write `normal_class`; oversampling-free NSL-KDD variant for two-stage runs |
| `requirements.txt` | Add pinned `torch` and `pytorch-tabnet` |
| `tests/test_two_stage.py` *(new)* | Label-map round trip, composition logic, probability rows sum to 1, resampling only touches the Stage 2 training split, explanations never receive synthetic rows (synthetic data, < 10 s) |
| `README.md` | New section "Two-stage pipeline and alert explanations" |

### Runner (CLI sketch)

```bash
.venv/bin/python Framework/two_stage.py \
    --data-dir CICIDS-2017/data/top \
    --stage1 lgbm --max-fpr 0.01 \
    --stage2 tabnet \
    --resample kmeans_smote        # none | smote | kmeans_smote
    --stage2-baseline lgbm \
    --seeds 42 43 44 45 46 \
    --explain-alerts --alert-sample 200 --xai-metrics
```

Outputs:
```
<data-dir>/outputs/two_stage/lgbm__tabnet_<resample>/seed<seed>/
    stage1/    model, metrics.json (FNR, FPR, P, R, F1, AUC), threshold.json
    stage2/    model.zip, metrics_oracle.json, label_map.json, resampling_log.json
    combined/  metrics.json (per-class P/R/F1/FNR + support), confusion.png, error_breakdown.json
    baselines/ stage2_lgbm/, single_stage_<model>/
    alerts/    alerts.jsonl, report.html
    xai/       faithfulness.csv, agreement.csv, stability.csv, timing.csv, global plots per stage
<data-dir>/outputs/two_stage/results.csv          one row per config × seed × split
<data-dir>/outputs/two_stage/summary_<id>.csv     mean ± std
```

---

## 7. Experiments

| ID | Question | Configuration | Key outputs |
|---|---|---|---|
| **E1** | Is LightGBM the right Stage 1 filter? | 7 existing models on binary labels × 3 datasets × 5 seeds | FNR, FPR, F1, AUC, training and inference time |
| **E2** | Best Stage 2 setup? (RQ2) | TabNet × {none, SMOTE, k-Means SMOTE}, plus LightGBM baseline (optional BiLSTM), on attack-only data (oracle) | Per-attack recall/F1/FNR with class sizes, macro-F1, resampling log |
| **E3** | Does two-stage beat single-stage? (RQ1, core result) | Best E1 + best E2 vs (a) TabNet trained single-stage, (b) the best single-stage model of [A] | Per-class FNR (rare classes highlighted), macro-F1, MCC, confusion matrices, error breakdown, mean ± std |
| **E4** | Miss rate vs false alarms | Stage 1 threshold sweep on validation, applied to test; precision/recall of the `low_stage2_confidence` flag | Curve of rare-class FNR vs FPR; false-alarm flag quality |
| **E5** | Can every alert be explained in practice? (RQ3) | Alert bundle for all test alerts | Explanation time per alert per method; HTML report with example alerts |
| **E6** | How good are the explanations? (RQ4, RQ5) | Deletion faithfulness, SHAP–LIME–mask agreement, stability across seeds and perturbations; per attack type | Tables per stage and attack type; top features vs Tables 10–12 of [A] |
| E7 *(optional)* | Fine-grained CICIDS | `--labels fine` (15 classes, as in [B]) | Heartbleed / SQLi / XSS FNR vs [B]'s Table 10 |
| E8 *(optional)* | Fourth dataset | UNSW-NB15 (as in [B]) | Only if time allows |

**Reporting rules:** always show class size (n) next to rare-class metrics. Never claim an improvement on a class with fewer than about 20 test rows without the seed variance beside it.

---

## 8. Work plan

| Phase | Tasks | Est. effort | Done when |
|---|---|---|---|
| **P0 Baseline** | Run the existing single-stage benchmark (NSL-KDD, then CICIDS/SIMARGL `top`) | 0.5 day + overnight runs | `summary_*.csv` for 3 datasets; reference (b) for E3 |
| **P1 Refactor** | Parametrise `CLASS_NAMES`; FNR/FPR and per-class FNR; `normal_class` in `meta.json`; oversampling-free NSL-KDD | 1 day | Single-stage results unchanged on NSL-KDD seed 42 |
| **P2 Stage 2** | Install PyTorch + TabNet; `tabnet_model.py`; `resample_attacks` with k-Means SMOTE and fallback | 1.5 days | TabNet trains on NSL-KDD attacks; resampling tests pass |
| **P3 Two-stage runner** | `two_stage.py`: composition, label maps, threshold, oracle + end-to-end + baselines, outputs | 2 days | `tests/test_two_stage.py` green; NSL-KDD run finishes |
| **P4 Experiments E1–E4** | 3 datasets × 5 seeds; `--max-rows` for slow models | 2–4 days (mostly compute) | Summary tables + confusion matrices |
| **P5 Alert explanations (E5)** | TreeExplainer path; `alert_explainer.py`; HTML report | 2 days | Bundle for every test alert; example report per dataset |
| **P6 Explanation quality (E6)** | `xai_metrics.py`: faithfulness, agreement, stability, timing | 2 days | Tables per stage and attack type |
| **P7 Optional** | E7 fine-grained CICIDS, E8 UNSW-NB15 | 1–3 days each | — |
| **P8 Write-up** | README section; thesis chapters: method, results, limitations (W1–W9) | ongoing | — |

Order of datasets in every phase: **NSL-KDD → CICIDS-2017 → SIMARGL2021**, smallest first so bugs show up early.

---

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| TabNet is data-hungry and some classes are tiny (Infiltration: 22 train / 11 test) | k-Means SMOTE + class weights; 5 seeds; class sizes in every rare-class table |
| k-Means SMOTE fails on very small classes | Tuned cluster settings; per-class fallback to SMOTE / random oversampling; logged per class |
| Synthetic rows distort explanations | Resampled rows are used for training only; SHAP/LIME backgrounds and explained alerts are real rows (tested) |
| False alarms get a confident attack type and explanation | `low_stage2_confidence` flag, evaluated in E4; error breakdown by stage |
| KernelSHAP too slow per alert | Per alert: TreeSHAP (Stage 1) and TabNet masks (Stage 2); KernelSHAP only on a sample, offline |
| Two deep-learning frameworks (TensorFlow for the single-stage DNN/MLP, PyTorch for TabNet) | Separate pinned versions in `requirements.txt`; TabNet code isolated in one module |
| LightGBM and PyTorch deadlock in one process on macOS (different OpenMP runtimes; found 2026-12-08) | Never train both in one process: one model per Stage 2 run; decided 2026-12-08: P3 runs Stage 1 (LightGBM) and Stage 2 (TabNet) in separate processes, exchanging saved models, probabilities and row indices via files |
| `pytorch-tabnet` last released in 2023 | Pin `torch`; smoke test in `tests/` catches version breakage |
| Two-stage gain small on SIMARGL (2 attack types) | SIMARGL used for Stage 1 and alert explanations only, stated explicitly |
| Comparability with the numbers published in [A] and [B] | Different splits and scalers: compare *trends* with the papers, *numbers* only within our own leak-free setup |

---

## 10. Open decision

- **CICIDS-2017 label granularity:** decided 2026-12-08: 7 grouped classes for E1–E6 (comparable with the P0 baseline); 15 fine-grained labels only as optional E7.

---

## 11. Expected contributions

1. A **leak-free, multi-seed two-stage NIDS** (LightGBM filter → TabNet with k-Means SMOTE), built on [B]'s idea and fixing its evaluation gaps W1–W4, on the three datasets of [A].
2. A **fair comparison** with [B]'s single-stage baseline and [A]'s seven single-stage models, focused on **rare-attack FNR**, plus a measured comparison of no oversampling, SMOTE and k-Means SMOTE.
3. **Per-alert explanations at both stages** ("why flagged", "why this attack type") from SHAP, LIME and TabNet's masks, delivered as an analyst-readable bundle, with explicit handling of false alarms.
4. A **quantitative evaluation of explanation quality** (faithfulness, agreement, stability, runtime), which neither reference paper provides.
