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
ước lượng precision. Unit/integration tests riêng của adapter: **8 passed**;
full suite sau khi thêm adapter đạt **256 passed, 5 warnings, 43,37 giây**
([receipt](results/test-suite-20261215-simargl-core.md)).

**Ranh giới bằng chứng:** đây là một model demo/core đã chạy được trên public
SIMARGL2021 và giúp lấp khoảng trống Core dataset đã ghi trước đó. Nó không làm
thay đổi E1 denominator, không nhập dữ liệu `ALERT` 2022, và không giải quyết
thiếu capture độc lập, reviewer SOC, perturbation bảo toàn cấu trúc hay SLA.
