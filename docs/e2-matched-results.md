# E2: kết quả đủ 40 lượt với ngân sách TabNet gần bằng nhau

Số liệu từ lượt chạy ngày 22/12/2026. Bản 09/12/2026 ở [results/e2-matched/](results/e2-matched/e2-matched-runs.csv); số TabNet của bản đó không tái lập được, xem [đối chiếu](results/colab-full-replay-20261222.md).

Đủ 5 seed (42–46) cho bốn cấu hình trên hai bộ, toàn bộ split đã tiền xử lý,
chỉ các dòng tấn công thật vào validation và test. NSL-KDD giữ bộ test chuẩn;
CICIDS-2017 dùng chia ngẫu nhiên theo dòng, **không** phải test theo ngày.
SMOTE chỉ áp dụng trên train; chỉ số E2 oracle không đo FPR hay lỗi Stage 1.
Dùng trần bước cập nhật gần bằng nhau cho ba cấu hình TabNet, và patience
xấp xỉ theo bước; số bước thực tế và nhịp kiểm định không nhất thiết bằng
nhau. LightGBM là đối chứng riêng, không ép trần cập nhật neural.

| Bộ | Cấu hình | Macro-F1 val | Macro-F1 test (mean ± SD) | MCC test | Bước TabNet thực chạy (ước lượng) |
|---|---|---:|---:|---:|---:|
| NSL-KDD | TabNet không resample | 0.8380 | 0.6115 ± 0.0240 | 0.6858 | 1,428–1,428 |
| NSL-KDD | TabNet + SMOTE | 0.9145 | 0.5732 ± 0.0515 | 0.6424 | 1,127–1,449 |
| NSL-KDD | TabNet + k-Means SMOTE | 0.8988 | 0.5845 ± 0.0938 | 0.6044 | 1,127–1,449 |
| NSL-KDD | LightGBM attack-only | 0.9986 | 0.7000 ± 0.0000 | 0.7216 | Không áp dụng |
| CICIDS-2017 | TabNet không resample | 0.7665 | 0.7345 ± 0.1030 | 0.9119 | 1,575–1,575 |
| CICIDS-2017 | TabNet + SMOTE | 0.7326 | 0.7532 ± 0.1225 | 0.8471 | 1,548–1,548 |
| CICIDS-2017 | TabNet + k-Means SMOTE | 0.6973 | 0.7124 ± 0.0668 | 0.8345 | 1,548–1,548 |
| CICIDS-2017 | LightGBM attack-only | 0.9739 | 0.9815 ± 0.0000 | 0.9943 | Không áp dụng |

## Đọc kết quả

- **NSL-KDD:** theo validation, LightGBM attack-only đứng đầu. Theo bảng test mô tả, LightGBM attack-only có macro-F1 cao nhất (0.7000); k-Means SMOTE so với SMOTE: 0.5845 so với 0.5732.
- **CICIDS-2017:** theo validation, LightGBM attack-only đứng đầu. Theo bảng test mô tả, LightGBM attack-only có macro-F1 cao nhất (0.9815); k-Means SMOTE so với SMOTE: 0.7124 so với 0.7532.

| Bộ | Lớp hiếm (support test) | Cấu hình | Recall test mean | F1 test mean |
|---|---|---|---:|---:|
| NSL-KDD | U2R (67) | TabNet không resample | 13.73% | 0.1685 |
| NSL-KDD | U2R (67) | TabNet + SMOTE | 47.76% | 0.1240 |
| NSL-KDD | U2R (67) | TabNet + k-Means SMOTE | 50.45% | 0.2898 |
| NSL-KDD | U2R (67) | LightGBM attack-only | 46.27% | 0.4276 |
| CICIDS-2017 | Infiltration (11) | TabNet không resample | 18.18% | 0.2412 |
| CICIDS-2017 | Infiltration (11) | TabNet + SMOTE | 100.00% | 0.6008 |
| CICIDS-2017 | Infiltration (11) | TabNet + k-Means SMOTE | 100.00% | 0.2952 |
| CICIDS-2017 | Infiltration (11) | LightGBM attack-only | 100.00% | 1.0000 |

Độ lệch chuẩn theo seed trên cùng một split; không phải độ bất định
theo nguồn thu thập. Báo support trước khi kết luận về lớp hiếm. Bảng
test không dùng để chọn lại cấu hình rồi công bố như đánh giá độc lập.

## Fallback thực tế

- NSL-KDD, TabNet + k-Means SMOTE: U2R: 2/5 seed dùng smote.
- CICIDS-2017, TabNet + k-Means SMOTE: Brute Force: 3/5 seed dùng smote, Infiltration: 5/5 seed dùng smote, Web Attack: 4/5 seed dùng smote.

[Xem từng seed](results/e2-matched-20261222/e2-matched-runs.csv) ·
[Recall/F1 từng lớp](results/e2-matched-20261222/e2-matched-classes.csv) ·
[Confusions, fallback và SHA-256](results/e2-matched-20261222/e2-matched-audit.json).
Xem [cách chạy và giới hạn](e2-matched-budget.md).

Bước kế: E3 so hệ hai tầng với các đối chứng đã chốt bằng validation, tính
báo giả và bỏ sót tại ngân sách FPR giống nhau, và bổ sung bằng chứng ngoài
capture. Không kết luận nghiệm thu E3 hay đổi kiến trúc chỉ từ oracle E2.
