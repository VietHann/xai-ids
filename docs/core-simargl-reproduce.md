# Core offline cho SIMARGL2021 public v1

`Framework/simargl_core.py` bổ sung đường **Stage 1** cho archive SIMARGL2021
public v1 schema `LABEL`: train LightGBM, đóng gói scaler/encoder/model/ngưỡng,
nhận feature CSV không nhãn và xuất quyết định cùng TreeSHAP cho alert. Theo
phạm vi hai tầng đã chốt, SIMARGL không chạy TabNet Stage 2. Đây không phải
adapter cho tệp sensor `ALERT` SIMARGL2022, PCAP, live traffic hoặc production.

## Chạy lại

Archive cần đúng bốn CSV thành viên của bản public đã audit; hash phải khớp
`docs/results/simargl-public-archive.json`. Cache E1 có receipt theo thành viên
được xác minh trước khi sao chép; cache gốc không bị sửa.

```sh
XAI_DATA_DIR=/path/to/private-archives scripts/local.sh run \
  python Framework/simargl_core.py train \
    --archive /data/simargl2021-v1.zip \
    --audit docs/results/simargl-public-archive.json \
    --cache-source /workspace/.local/runs/simargl2021-public-e1-cache \
    --work /work/simargl-core-cache \
    --out /work/simargl-core-bundle --seed 42 --threads 2
```

Nếu không có cache được kiểm receipt, bỏ `--cache-source`; runner đọc archive
theo chunk, kiểm schema/hash/số dòng rồi tạo cache mới. Output bundle phải là
thư mục mới hoặc rỗng. Tài liệu lệnh detect dùng schema feature public:

```sh
scripts/local.sh run python Framework/simargl_core.py detect-and-explain \
  --bundle /work/simargl-core-bundle \
  --input-csv /work/simargl-features.csv --id-column FLOW_ID \
  --out-json /work/simargl-alerts.json --out-html /work/simargl-alerts.html \
  --max-explained 2
```

CSV phải có đúng 12 cột `TOP_FEATURES` theo đúng thứ tự từ
[`simargl_preprocessing.py`](../RoEduNet-SIMARGL2021/simargl_preprocessing.py),
không có `LABEL` hoặc `ALERT`. `PROTOCOL_MAP` là chuỗi; trường số phải hữu hạn.
Tên cột ID chỉ được giữ lại khi chỉ định `--id-column`. Model package kiểm SHA
trước khi load; hash phát hiện hỏng file nhưng không phải chữ ký xác thực.

## Lượt seed 42 đã chạy

Model được train trên Colab T4 VM bằng **CPU LightGBM** (14,35 giây; T4 được cấp
phát nhưng protocol LightGBM này không dùng CUDA). Runtime: Python 3.13.18,
NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.5.2, LightGBM 4.7.0 và joblib
1.5.3. Nguồn archive SHA-256:
`489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40`.

Train dùng part 1–2 (**923.449 vector/label pair phân biệt**); part 3 strict
validation có 172.786 Normal và 75 Attack mới. Ngưỡng chọn từ validation với
ngân sách FPR 1% là `0.00319597944`; FPR validation **0,9995%**, FNR **26,67%**.
Part 4 strict test có 173.450 Normal và **39 Attack mới, tất cả Port Scanning**:

| Split/phạm vi | FPR | FNR | TP / FP / TN / FN | Ghi chú |
|---|---:|---:|---|---|
| Strict test, vector mới | 1,1975% | 76,9231% | 9 / 2.077 / 171.373 / 30 | Không có DoS; chỉ 39 attack |
| Toàn part 4, vector/nhãn phân biệt | 2,5739% | 60,0000% | 26 / 6.415 / 242.813 / 39 | Có overlap với part trước |
| Toàn part 4, theo tần suất dòng nguồn | 95,3119% | 0,0127% | 699.082 / 24.805.940 / 1.220.135 / 89 | Phân phối tần suất khác hẳn vector phân biệt |

Các mẫu số cho kết luận khác nhau rõ rệt. Không dùng dòng lặp để che tỷ lệ
báo giả trên vector mới, cũng không coi 39 Port Scanning là đại diện cho DoS
hoặc capture độc lập. Kết quả đầy đủ/support/hash nằm ở
[JSON evaluation](results/simargl-core-public-seed42.json); hash model, receipt
Colab và kiểm bundle portability nằm ở
[receipt](results/simargl-core-public-seed42-receipt.json). Bundle riêng được
giữ local tại `.local/runs/simargl-core-public-lbl-result/`, không commit model
hoặc vector raw.

Đã kiểm portability bằng cách nạp bundle Colab trong Docker Core Python 3.12,
chạy hai feature row thật từ archive qua detect→TreeSHAP→JSON/HTML; cả hai được
route thành alert trong smoke sample, SHAP raw-margin additivity error lớn nhất
`4,44×10⁻¹⁵`. Đây chỉ là kiểm đường code, không phải benchmark hiệu năng hay
ước lượng precision. Core, benchmark summary và forward-stage targeted tests:
**13 passed**; receipt Core trước đó đạt **261 passed**; suite sau runner E5
Stage 1 LIME đạt **265 passed, 5 warnings, 42,09 giây**
([receipt lịch sử](results/test-suite-20261216-e5-stage1-lime-resume.md)).
Suite tại thời điểm receipt Core SIMARGL đạt **280 passed, 4 warnings, 44,53 giây**
([receipt](results/test-suite-20261216-trustlab-transfer.md)).

Đã tái kiểm tra ngày 17/12/2026 trên batch feature-only part4 **249.293 dòng**:
copy nguyên bundle sang thư mục mới, nạp từ vị trí đó trong Docker CPU, xuất
JSON và HTML. Model SHA trước/sau copy trùng; **6.441** dòng được route Attack,
**2** alert có TreeSHAP theo giới hạn `--max-explained 2`; toàn bộ record, quyết
định và giải thích giống từng dòng với output full-CLI đã có. Additivity error
lớn nhất `6,66×10⁻¹⁵`; thời gian scoring **309,87 ms**. Đây là portability/e2e
re-audit trên cùng benchmark đã nghiên cứu, không phải holdout mới, traffic live
hay SLA. Hash input/output và giới hạn nằm trong [reaudit receipt](results/simargl-core-portability-reaudit-20261217.json);
JSON/HTML row-level mới được giữ ngoài Git tại `.local/runs/simargl-portability-reaudit-20261217/`.

Đã chạy lại CLI Core ngày 19/12/2026 bằng Docker CPU với bundle seed 42 hiện có:
mẫu feature-only mixed có 4 dòng, 2 alert và 2 TreeSHAP; mẫu clear có 2 dòng,
0 alert và 0 giải thích. Không fit lại model/ngưỡng và không đọc nhãn. Đây là
kiểm tra cả nhánh có/không alert, không phải metric nghiên cứu mới. Hash bundle,
code, input/output và số lượng tổng hợp nằm trong [receipt](results/core-simargl-cli-post-audit-20261219.json);
CSV/JSON/HTML theo dòng ở `.local/runs/simargl-cli-post-audit-20261219/`.

## Benchmark Core trên batch feature công khai

Runner `scripts/benchmark_simargl_core.py` lấy part 4 từ cache có receipt,
bỏ nhãn và multiplicity khỏi input, rồi đo năm lần transform+score trên
249.293 vector/label representatives. Docker Core giới hạn 2 thread; Python
3.12, cùng bundle seed 42. Ngưỡng được giữ cố định từ validation.

| Phép đo | Kết quả |
|---|---:|
| Transform + scoring, 249.293 hàng, p50 / p95 qua 5 lượt | 0,374 / 0,419 giây |
| Throughput score tại p50 | ~665.800 hàng/giây |
| TreeSHAP gồm khởi tạo explainer, 2 alert, p50 / p95 qua 5 lượt | 0,071 / 0,109 giây |
| Full CLI: đọc CSV, score, giải thích tối đa 2 alert, JSON + HTML | 8,03 giây; ~31.044 hàng/giây end-to-end |
| Output full CLI | JSON 61,2 MB; HTML 25,0 MB |

Full CLI dự đoán 6.441 alert trong batch; chỉ **2** được giải thích theo cap,
không phải census XAI. Additivity TreeSHAP tối đa `6,66×10⁻¹⁵`. Đây là đo runtime
trên CPU Docker với feature rows benchmark, không đọc nhãn để đánh giá, không
phải traffic replay, SOC workload hay SLA. Part 4 đã được dùng trong nghiên
cứu và các vector là đại diện theo cặp feature/label, không cân theo tần suất
dòng nguồn. Bảng/hash đầy đủ ở
[benchmark JSON](results/simargl-core-public-perf-seed42.json); input, full
JSON/HTML row-level ở `.local/runs/simargl-core-perf-full-cli/` và không commit.

Chạy lại khi đã có bundle và cache part4:

```sh
XAI_THREADS=2 scripts/local.sh run python scripts/benchmark_simargl_core.py \
  --bundle /work/simargl-core-public-lbl-result/simargl-core-bundle \
  --cache-dir /work/simargl-core-verified-cache-v2 \
  --work-dir /work/simargl-core-perf-full-cli \
  --out /work/simargl-core-perf-full-cli/benchmark.json \
  --runs 5 --max-explained 2
```

**Ranh giới bằng chứng:** đây là một model demo/core đã chạy được trên public
SIMARGL2021 và giúp lấp khoảng trống Core dataset đã ghi trước đó. Nó không làm
thay đổi E1 denominator, không nhập dữ liệu `ALERT` 2022, và không giải quyết
thiếu capture độc lập, reviewer SOC, perturbation bảo toàn cấu trúc hay SLA.

Trên source ZIP hiện hành commit `3c00c34`, bundle SIMARGL2021 public v1
`LABEL` chạy lại mixed 4 dòng/2 alert/2 TreeSHAP và clear 2 dòng/0 alert.
Receipt chung gồm hash archive, code, bundle, input và JSON/HTML ở
[biên nhận E2E ba benchmark](results/core-three-benchmark-source-zip-e2e-20261221.json).
Đây là kiểm thử offline Stage 1, không đổi mẫu số E1 và không phải holdout mới.

## LIME Stage 1 (từ 22/12/2026)

`detect-and-explain` mặc định thêm LIME Stage 1 cạnh TreeSHAP cho mỗi cảnh báo; tắt bằng `--no-stage1-lime`. LIME cần các dòng nền lấy từ train, được `train` lưu trong bundle (`lime-background.npy`, có hash). Bundle tạo trước ngày này không có file đó: kết quả ghi `stage1_lime` là `unavailable` và vẫn có TreeSHAP. Muốn có LIME thì train lại bundle.

Đã kiểm bằng lượt train lại seed 42 từ archive public v1: ngưỡng và chỉ số strict-test trùng bundle đã công bố; trên 12 dòng thật có 7 cảnh báo, cả 7 có TreeSHAP và LIME. Con số này chỉ xác nhận chức năng, không đo độ trung thực của LIME.
