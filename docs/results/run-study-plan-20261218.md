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

SIMARGL was excluded from this 2026-12-18 dry-run. At that audit commit, the
prepared split visible to the planner still used archive-wide label curation;
that split is historical and must not be scheduled as a leakage-free rerun.
The later grouped-vector SIMARGL result is now the primary E1 denominator
member and has its own verified input, protocol, and receipts. This plan audit
checks command construction only; it is not evidence that the 49 commands were
run as one orchestrated execution or that their scientific outputs changed.

## Kiểm tra plan hiện hành (20/12/2026)

- Planner source: `143212a7eb08bbe8447c4add811baec49b2c2b79` (`Allow SIMARGL-only E6 study planning`); split SIMARGL đầu vào là `.local/runs/simargl2021-public-grouped-vector-v1`.
- Mode: `--plan-only`; lần kiểm này không train, score, hay tạo output nghiên cứu.
- Plan: **51 lệnh** — E1: 1, E2: 1, E3: 31 (1 prepare + 30 evaluations), E4: 10, E5: 3, E6: 5.
- E1, E5 và E6 Stage 1 có SIMARGL2021 public-LABEL grouped-vector; SIMARGL2022 không được đưa vào mẫu số.
- Invocation:

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python scripts/run_study.py \
  --nsl-kdd /work/nsl-seed42/prepared \
  --cicids-2017 /work/cic-seed42/prepared \
  --nsl-bundle /work/nsl-seed42 --nsl-test /data/nsl-kdd/KDDTest+.txt \
  --cic-bundle /work/cic-seed42 --cic-raw /data/cicids-2017 \
  --simargl2021 /work/simargl2021-public-grouped-vector-v1 \
  --core-bundles-root /work \
  --work /work/run-study-current-plan-20261220 --plan-only
```

Không có thư mục E2/E3 ma trận đầy đủ dưới `.local/runs/` để runner tái dùng;
có các bundle Core riêng theo seed, nhưng chúng không thay thế ma trận E2/E3
đầy đủ. Vì vậy plan không phải một lần chạy E1–E6 tự động đã hoàn tất. Kết quả
từng giai đoạn và receipts được báo ở các tài liệu E1–E6 tương ứng; chạy nguyên
chuỗi lại sẽ fit lại nhiều lượt đã có kết quả, nên chưa thực hiện một rerun máy
móc chỉ để tạo receipt orchestrator. Cần phân biệt “các giai đoạn đã chạy riêng
và có artifacts” với “toàn chuỗi đã được chạy trong một invocation”.
