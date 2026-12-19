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
- Plan sau sửa phạm vi E5 ngày 20/12: **59 lệnh** — E1: 1, E2: 1, E3: 31 (1 prepare + 30 evaluations), E4: 10, E5: 11 (5 seed × NSL-KDD, 5 seed × CICIDS-2017, 1 SIMARGL runner tự census đủ seed), E6: 5.
- E1, E5 và E6 Stage 1 có SIMARGL2021 public-LABEL grouped-vector; SIMARGL2022 không được đưa vào mẫu số.
- Invocation:

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python scripts/run_study.py \
  --nsl-kdd /work/nsl-seed42/prepared \
  --cicids-2017 /work/cic-seed42/prepared \
  --nsl-bundle /work/nsl-seed42 --nsl-test /data/nsl-kdd/KDDTest+.txt \
  --cic-bundle /work/cic-seed42 --cic-raw /data/cicids-2017 \
  --simargl2021 /work/simargl2021-public-grouped-vector-v1 \
  --core-bundles-root /work --e5-bundles-root /work \
  --work /work/run-study-current-plan-20261220 --plan-only
```

Runner hiện yêu cầu đủ bundle `nsl-seed42..46` và `cic-seed42..46` cho E5 native; nếu thiếu bundle root thì dừng với lỗi thay vì âm thầm chỉ census một seed. Kết quả mỗi seed có work/report/receipt riêng.

Không có thư mục E2/E3 ma trận đầy đủ dưới `.local/runs/` để runner tái dùng;
có các bundle Core riêng theo seed, nhưng chúng không thay thế ma trận E2/E3
đầy đủ. Vì vậy plan không phải một lần chạy E1–E6 tự động đã hoàn tất. Kết quả
từng giai đoạn và receipts được báo ở các tài liệu E1–E6 tương ứng; chạy nguyên
chuỗi lại sẽ fit lại nhiều lượt đã có kết quả, nên chưa thực hiện một rerun máy
móc chỉ để tạo receipt orchestrator. Cần phân biệt “các giai đoạn đã chạy riêng
và có artifacts” với “toàn chuỗi đã được chạy trong một invocation”.

## Tái kiểm E5 full-census artifacts (20/12/2026)

Đối chiếu trực tiếp mười thư mục `.local/runs/e5-full-{nsl,cicids}-seed42..46/`:
cả 5 seed NSL-KDD đều có 89/89 shard, 22.544/22.544 dòng; cả 5 seed
CICIDS-2017 đều có 136/136 shard, 277.776/277.776 dòng. Tổng số routed trong
shard khớp `full-summary.json` ở cả mười thư mục. Các SHA mã trong mỗi manifest
đều khớp một blob lịch sử trong Git (`e5_full_nsl.py`/`e3_matched_fpr.py` tại
`a13e076a`, `e5_explain_alerts.py` tại `4fe73694`, `tabnet_model.py` tại
`7a98b4a9`). Ba file phụ trợ hiện có SHA khác vì những cập nhật sau đó; do đó
đây là xác minh tính toàn vẹn theo đúng snapshot mã lịch sử đã ghi trong receipt,
không phải chạy lại bằng HEAD hiện tại. Các kết quả và shard nguyên bản được giữ
nguyên; không cộng hay thay mẫu số E1. Việc này xác nhận lại E5 full-census, nhưng
không thay thế ma trận E2/E3 còn thiếu trong output root của `run_study.py` và
không chứng minh chuỗi E1–E6 đã chạy tự động một lần.
