# Explainable AI for Network Intrusion Detection Systems (XAI-NIDS)

> **Tiếp quản dự án:** đọc [bàn giao và roadmap](docs/HANDOFF.md) trên `main` để biết bản demo hai tầng, kết quả đã kiểm chứng và việc còn thiếu. Bản này là mốc nghiên cứu offline, chưa phải gói production hay xác nhận nghiệm thu cả đề án.

> **Bản thảo nghiên cứu:** [thesis draft 3 chương](docs/thesis-draft.md) tổng hợp mục tiêu, phương pháp, ma trận thực nghiệm, kết quả âm tính, giới hạn và tài liệu tham khảo từ các artifacts đã kiểm. Bản thảo cần người hướng dẫn rà soát trước khi nộp.
>
> **Đối chiếu tài liệu gốc:** [audit 5 tài liệu bàn giao và 2 bài báo nền](docs/source-literature-audit.md), gồm scope, bảng số liệu, phương pháp và các giới hạn; file gốc có hash trong `docs/handoff-original/`.

**Colab replay cuối ngày 20/12/2026:** ma trận E1 105/105, E2 40/40 và các
artifact E3–E6 đã được lưu cùng report receipts. Primary SIMARGL vẫn dùng
SIMARGL2021 public `LABEL`; E6 báo rõ surrogate fidelity còn yếu và chưa có
SOC rating/capture holdout độc lập. Xem [báo cáo kết quả và giới hạn](docs/results/colab-full-replay-20261220.md).

This repository implements and benchmarks **Explainable AI (SHAP, LIME, and Xplique)** methods across seven machine learning and deep learning classifiers on three network intrusion detection benchmarks:

1. **NSL-KDD** (`Framework/` and `NSL-KDD/`)
2. **CICIDS-2017** (`CICIDS-2017/`)
3. **RoEduNet-SIMARGL2021** (`RoEduNet-SIMARGL2021/`)

---

## 1. Environment Setup

Use the [local Linux CPU runtime](docs/local-runtime.md) for the current research and Core demo. On the Intel Mac, Docker supplies Python 3.12, PyTorch CPU and OpenMP. The benchmark target adds TensorFlow for E1 MLP and DNN.

```bash
scripts/local.sh build core
scripts/local.sh run python -m pytest -q -p no:cacheprovider
```

The older single-stage and notebook examples below assume an existing writable Python environment. For a local container run, use `/data` for original inputs and `/work` for prepared splits and outputs. See the [local instructions](docs/local-runtime.md) for the full train and demo commands. The model runner reports `hgb_fallback` only when that alternative is explicitly enabled.

The current offline Core entrypoints are [NSL-KDD](docs/core-nsl-reproduce.md),
[CICIDS-2017](docs/core-cicids-reproduce.md), and
[SIMARGL2021 public v1 (`LABEL`), Stage 1 only](docs/core-simargl-reproduce.md).
The older SIMARGL preprocessing example below expects sensor CSVs with `ALERT`;
keep that schema separate from the public archive and the separately reported
SIMARGL2022 results.
The supplementary [SIMARGL2021 grouped-vector E1 protocol](docs/simargl-public-grouped-vector.md)
retains conflicting-label vectors and assigns identical vectors to one split;
its separate 35-run Colab matrix is complete and does not change the primary
acceptance denominator.

**Latest external transfer (19/12/2026):** five frozen CICIDS-2017 E1
LightGBM models were scored on six CTU-IDSEVAL-6 v1 captures after a
score-blind join gate. The joined subset retained 15,238/182,931 CICFlowMeter
rows (8.33%); FPR was 0.63% and FNR 85.27% ± 7.83 percentage points across
model seeds. Malware-1 AUC was 0.008, while pooled AUC was 0.871. This is a
cross-dataset/cross-extractor diagnostic with publisher labels and uneven join
coverage; it does not alter the SIMARGL2021 `LABEL` denominator or establish
confirmatory capture generalization. See the [report, per-capture tables,
figure and receipts](docs/ctu-idseval6-stage1-transfer.md).

**Current software verification:** 462 tests passed, none skipped, 19 upstream
or deprecation warnings on the local Docker packet image
([receipt](docs/results/test-suite-20261220-final-completion-audit.md)). The latest
source and Colab replay handoff is in
`.local/runs/final-delivery-colab-20261220/`. The source ZIP excludes datasets;
the replay archive includes derived per-sample scores and model artifacts, but
no raw PCAP.

The exploratory [GeNIS PCAP transfers](docs/genis-cicids-transfer.md) score frozen CICIDS-2017 Stage 1 models across multiple independently extracted attack scenarios. The [post-score shift diagnostic](docs/genis-shift-diagnostic.md) compares the mapped attack/benign flows with CICIDS training rows and reports sampled TreeSHAP summaries; both remain outside E1/E6 and make no causal claim.

---

## 2. Legacy NSL-KDD Training Example (`Framework/`)

The steps in this section document the original single-stage preprocessing and
training scripts. They are retained for historical reproduction and are not
the current two-stage Core workflow. For the maintained, hash-bound train,
package, resume, detect-and-explain path, follow the
[NSL-KDD Core runbook](docs/core-nsl-reproduce.md) and the
[Docker local runtime guide](docs/local-runtime.md). The legacy commands below
expect a writable host Python environment and create intermediate files under
`Framework/`; do not mix those outputs with the Core bundles.

### Step 1: Dataset Placement
Ensure both `KDDTrain+.txt` and `KDDTest+.txt` are inside `Framework/`:
```bash
curl -fL "https://raw.githubusercontent.com/defcom17/NSL_KDD/master/KDDTrain%2B.txt" -o Framework/KDDTrain+.txt
curl -fL "https://raw.githubusercontent.com/defcom17/NSL_KDD/master/KDDTest%2B.txt" -o Framework/KDDTest+.txt
```

### Step 2: Leak-Free Preprocessing
Holds out a stratified validation split (default 10%, `--val-size`) from `KDDTrain+.txt`, fits `OneHotEncoder(handle_unknown='ignore')` and `StandardScaler` on the remaining training rows only, applies them to the validation set and `KDDTest+.txt` with aligned columns, oversamples the training split only, and writes `X/Y_{train,val,test}.pkl` into `Framework/`:

```bash
.venv/bin/python Framework/NSL_preprossing.py --oversample capped
```

### Step 3: Model Training & Evaluation
Models: `ada`, `knn`, `mlp`, `rf`, `dnn`, `lgbm`, `svm` (linear SVM with sigmoid calibration), plus `logreg` (SGD logistic regression, formerly mislabelled `svm`). `all` runs the 7 benchmark models. MLP, DNN and LightGBM use early stopping on the **validation** split; `KDDTest+` is used only for final reporting.

```bash
# Random Forest with SHAP + LIME explanations of test row 0
.venv/bin/python Framework/All_models.py --model rf --explain --shap-samples 100 --row-index 0

# Benchmark the 7 models over 5 seeds (mean ± std summary)
.venv/bin/python Framework/All_models.py --model all --seeds 42 43 44 45 46 --quiet
```

Outputs in `Framework/outputs/`:
- `runs/<model>/seed<seed>/`: trained model (`model.joblib` / `model.keras`), `metrics.json` (validation + test metrics, confusion matrices, early-stopping info), `test_proba.npy`
- `results.csv`: one row per model × seed × split, appended across invocations (`invocation_id` column)
- `summary_<invocation_id>.csv`: mean ± std over seeds for that invocation
- `explanations/<model>/seed<seed>/`: SHAP bar / beeswarm / waterfall and LIME plots (first seed only). The waterfall and LIME plots for `--row-index N` explain the same test row.
- `shap_cache/`: SHAP values keyed by a fingerprint of the model, evaluation rows and explainer settings, so stale results are never reused.

All SHAP values are in probability space (TreeExplainer for RandomForest, KernelExplainer on `predict_proba` for all other models), verified by an additivity check printed at runtime.

---

## 3. CICIDS-2017 and RoEduNet-SIMARGL2021

Both suites use the same runner as NSL-KDD. Each has a leak-free preprocessing script that writes
`X/Y_{train,val,test}.pkl` and a `meta.json` (class names, feature list, settings) into `<suite>/data/<top|all>/`:
seeded stratified train/val/test split (default 60/10/30, `--test-size` / `--val-size`), scaler and one-hot encoder fit on the
training split only, optional training-only oversampling (`--oversample balance`; default `none`, since the models
use balanced class weights), and `--max-rows N` for a stratified subsample when running slow models (KNN, SVM,
KernelSHAP) on millions of rows. `top` / `all` reproduce the feature subsets of the original `*_final.py` /
`*_all_final.py` scripts, which are kept in each suite's `legacy/` folder for reference only (see the README there for
why their numbers should not be used).

```bash
# CICIDS-2017: 8 MachineLearningCVE CSVs in cicids_db/ (or Framework/cicids-2017/, or --raw-dir)
.venv/bin/python CICIDS-2017/cicids_preprocessing.py --features top
.venv/bin/python Framework/All_models.py --data-dir CICIDS-2017/data/top --model all --seeds 42 43 44 45 46 --quiet

# RoEduNet-SIMARGL2021: sensor CSVs in sensor_db/ (or Framework/sigma/, or --raw-dir)
.venv/bin/python RoEduNet-SIMARGL2021/simargl_preprocessing.py --features top
.venv/bin/python Framework/All_models.py --data-dir RoEduNet-SIMARGL2021/data/top --model all --seeds 42 43 44 45 46 --quiet
```

- **CICIDS-2017** classes: BENIGN, DoS/DDoS (incl. Heartbleed), PortScan, Brute Force (FTP/SSH-Patator),
  Web Attack, Bot, Infiltration. Blank rows and rows with inf/NaN features are dropped, then exact duplicates.
- **RoEduNet-SIMARGL2021** classes: Normal, Denial of Service, Port Scanning (`--include-malware` adds the 571-row
  malware capture). The identifier/time columns `FLOW_ID`, `TOTAL_FLOWS_EXP`, `FIRST_SWITCHED`, `LAST_SWITCHED`,
  `L4_SRC_PORT`, `L4_DST_PORT` are excluded: each capture file holds a single class, so they identify the class.

Outputs go to `<data-dir>/outputs/` with the same layout as NSL-KDD.

## 4. Xplique

`Xplique/` requires the external `IGTD_Functions.py` module from the [IGTD repository](https://github.com/zhuyitan/IGTD) and the `xplique` package.

## 5. Two-stage pipeline

Stage 1 (LightGBM, normal vs attack) decides which flows raise an alert; Stage 2 (TabNet, trained on attack rows only)
names the attack type of each alert. The alert threshold is the most sensitive one whose false-alarm rate on the
validation split stays within `--max-fpr` (default 0.01). Resampling (`none`, `smote`, `kmeans_smote`) is applied to
the Stage 2 training split only. Each stage runs in its own process: LightGBM and PyTorch can deadlock when used in
one process on macOS.

```bash
# NSL-KDD without the default oversampling, so that Stage 2 resampling is the only one
.venv/bin/python Framework/NSL_preprossing.py --oversample none --output-dir Framework/data/nsl_none

# Stage 2 alone on attack rows (Stage 1 assumed perfect)
.venv/bin/python Framework/stage2.py --data-dir Framework/data/nsl_none --model tabnet --resample kmeans_smote --seeds 42

# Single-stage TabNet on all classes (comparison model)
.venv/bin/python Framework/stage2.py --data-dir Framework/data/nsl_none --model tabnet --resample kmeans_smote --all-classes --seeds 42

# Two-stage system: Stage 1, Stage 2 and their combination for each seed
.venv/bin/python Framework/two_stage.py run --data-dir Framework/data/nsl_none --resample kmeans_smote --seeds 42 43 44 45 46
```

`two_stage.py` writes `<data-dir>/outputs/two_stage/lgbm__tabnet_<resample>/seed<seed>/{stage1,stage2,combined}/`
(threshold, probabilities, models, metrics and an error breakdown: attacks missed by Stage 1, false alarms and the
attack type they received, detected attacks given the wrong type) and a `results.csv` with three views per seed and
split: `stage1`, `stage2_oracle` (true attack rows only) and `end_to_end`.

### Stage 1 validation-budget audit

Choose thresholds on validation, keep them fixed for held-out test diagnostics, and report false alarms,
misses, support, precision and a descriptive row-level Wilson FPR interval. The audit also reports a fixed
0.5 reference. Neither an empirical validation budget nor a row-level interval guarantees deployment FPR.

```bash
.venv/bin/python Framework/two_stage.py stage1 --data-dir Framework/data/nsl_none \
    --seed 42 --max-fpr 0.01 --out /tmp/xai-stage1
.venv/bin/python Framework/two_stage.py audit-thresholds --data-dir Framework/data/nsl_none \
    --stage1-dir /tmp/xai-stage1 --out /tmp/xai-threshold-audit.json
```

The default budget points are 0%, 0.1%, 0.5%, 1%, 2%, 5%; override with `--budgets` as fractions in [0, 1].
If no observed threshold meets the validation budget, the runner explicitly selects no alerts and reports
100% validation FNR rather than exceeding the budget. The audit checks the new score manifest (SHA-256
of validation/test features, labels, scores, and dataset metadata where present). Re-run Stage 1 if the
manifest is missing. Only use trusted preprocessing artifacts. This tool audits Stage 1, not Stage 2
classification or the P4 low-confidence flag. Do not choose a budget or threshold by optimizing the test table.

See [the Stage 1 threshold audit notes](docs/p4-threshold-audit.md) for the smoke-run results and limitations.
