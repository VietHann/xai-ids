# Core offline cho SIMARGL2022 sensor v1 (`ALERT`)

Đây là adapter Stage 1 riêng cho sensor H2020 SIMARGL2022 v1. Nó không thay
SIMARGL2021 public v1 (`LABEL`) trong mẫu số E1 chính; kết quả E1 `ALERT`
35 lượt vẫn được báo riêng.

## Dữ liệu và protocol

- Nguồn: 18 capture CSV SIMARGL2022 v1 đã khóa trong
  [inventory](results/simargl2022-sensor-inventory.json); malware capture bị
  loại theo protocol gốc. Loader kiểm SHA-256, kích thước, số dòng và `ALERT`
  của từng capture.
- Đặc trưng: cùng 12 trường raw top-feature của pipeline SIMARGL, bỏ ID/time
  và các cột có khả năng nhận dạng capture.
- Chia capture-day nghiêm ngặt: 15–18/03/2022 train, 19/03 validation,
  20/03 test. Vector lặp ở split sau bị loại; scaler/encoder chỉ fit trên train.
- Model: LightGBM nhị phân Normal/Attack, seed 42. Ngưỡng chọn trên validation
  theo FPR budget 1%; không điều chỉnh bằng test.

## Kết quả chạy

| Split | Normal | DoS | Port Scanning | FPR | FNR |
|---|---:|---:|---:|---:|---:|
| Train | 1.822.385 | 7.677 | 156 | — | — |
| Validation | 165.238 | 0 | 15 | 0,997% | 0/15 |
| Test | 68.683 | 0 | 14 | 1,385% | 0/14 |

Ngưỡng validation là `0.00042784080016329735`. Trên test, confusion counts
là TN 67.732, FP 951, FN 0, TP 14; ROC-AUC `0.99966`, average precision
`0.24335`. Do tỉ lệ attack rất thấp, precision test chỉ `1,45%` dù recall
quan sát được là 14/14. Mười bốn Port Scanning là toàn bộ support attack ở
test; validation/test không có DoS, nên không thể kết luận recall cho DoS hay
độ ổn định trên capture khác. FPR test cũng vượt budget 1% đã đặt ở validation.
FNR Wilson 95% row-level là `0–20,39%` trên validation (0/15 misses) và
`0–21,53%` trên test (0/14). Đây là interval mô tả, giả định các dòng độc lập;
nhiều dòng cùng capture có thể tương quan nên không xem đây là khoảng tin cậy
theo capture hay holdout độc lập.

Ma trận E1 LightGBM cùng split có đủ seed 42–46: test FPR trung bình
`1,3782% ± 0,0171%`, FNR `0/14` ở cả 5 seed (`0 ± 0`), precision
`1,4576% ± 0,0179 pp`, ROC-AUC `0,999603 ± 0,000038`, AP
`0,218996 ± 0,017253`. Năm seed chấm lặp trên cùng 14 attack rows, không phải
70 mẫu độc lập. Xem [E1 results và receipts](simargl2022-e1-capture-day.md).

LightGBM fit trong 32,46 giây trên Docker CPU local, 2 thread. Không dùng GPU:
đoạn train này ngắn và cấu hình LightGBM hiện tại chạy CPU. Evaluation report
ghi runtime, support, source identities, capture split, package versions và
hash của source/model. Bản JSON aggregate là
[evaluation](results/simargl2022-core-alert-seed42.json).

Kết quả seed 42 khớp chính xác artifact E1 SIMARGL2022 đã có: threshold,
confusion counts, FPR/FNR, precision, ROC-AUC, average precision và best
iteration đều parity; regression test so sánh hai JSON trực tiếp. E1 cùng seed
ghi thời gian fit khác vì nó được chạy trong môi trường/runtime khác; thời gian
không dùng làm parity criterion.

## Inference và giải thích

Smoke test dùng hai hàng raw feature CSV, không có nhãn: một hàng normal và
một hàng port scan. CLI tạo một alert và một TreeSHAP explanation; maximum
additivity error `1.24×10⁻¹⁴`. Mẫu có IDs và không được đưa vào repo/gói aggregate.
Inference chỉ hỗ trợ offline feature CSV; chưa đọc PCAP/live traffic, không có
Stage 2, reviewer validation hay SLA.

Đã copy bundle sang thư mục mới rồi chạy lại cùng input: decisions, scores và
TreeSHAP values trùng chính xác. Receipt aggregate ghi tại
[portability check](results/simargl2022-core-portability-20261218.json). Đây
là kiểm tra di chuyển thư mục trong cùng Docker runtime, chưa phải kiểm tra
chéo hệ điều hành hoặc phiên bản thư viện.

## Chạy lại

Với Docker image `xai-ids:packet`, inventory/raw directory đã kiểm ở
`/data/raw` và output directory mới:

```bash
XAI_IMAGE=xai-ids:packet XAI_DATA_DIR=/path/to/simargl2022-v1 \
XAI_WORK_DIR=/path/to/xai-ids/.local/runs XAI_MEMORY=7g XAI_THREADS=2 \
scripts/local.sh run python Framework/simargl2022_core.py train \
  --raw-dir /data/raw \
  --out /work/simargl2022-core-alert-result/bundle \
  --seed 42 --threads 2
```

Để detect và giải thích, đưa bundle mới train vào `--bundle`, một feature CSV
không nhãn vào `--input-csv`, rồi chỉ định `--out-json` và `--out-html` mới.
Schema phải khớp chính xác 12 raw feature đã khóa. Artifact model nằm ngoài Git;
không chạy lại vào thư mục bundle đã có dữ liệu.

## LIME Stage 1 (từ 22/12/2026)

`detect-and-explain` mặc định thêm LIME Stage 1 cạnh TreeSHAP cho mỗi cảnh báo; tắt bằng `--no-stage1-lime`. LIME cần các dòng nền lấy từ train, được `train` lưu trong bundle (`lime-background.npy`, có hash). Bundle tạo trước ngày này không có file đó: kết quả ghi `stage1_lime` là `unavailable` và vẫn có TreeSHAP. Muốn có LIME thì train lại bundle.

Phần này dùng chung mã với Core SIMARGL2021 và có test tự động. Chưa train lại bundle SIMARGL2022 từ dữ liệu sensor gốc sau thay đổi này.
