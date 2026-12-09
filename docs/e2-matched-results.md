# E2: kết quả đủ 40 lượt với ngân sách TabNet gần bằng nhau

Đủ 5 seed (42–46) cho bốn cấu hình trên hai bộ, toàn bộ split đã tiền xử lý,
chỉ các dòng tấn công thật vào validation và test. NSL-KDD giữ bộ test chuẩn;
CICIDS-2017 dùng chia ngẫu nhiên theo dòng, **không** phải test theo ngày.
SMOTE chỉ áp dụng trên train; chỉ số E2 oracle không đo FPR hay lỗi Stage 1.
Dùng trần bước cập nhật gần bằng nhau cho ba cấu hình TabNet, và patience
xấp xỉ theo bước; số bước thực tế và nhịp kiểm định không nhất thiết bằng
nhau. LightGBM là đối chứng riêng, không ép trần cập nhật neural.

| Bộ | Cấu hình | Macro-F1 val | Macro-F1 test (mean ± SD) | MCC test | Bước TabNet thực chạy (ước lượng) |
|---|---|---:|---:|---:|---:|
| NSL-KDD | TabNet không resample | 0.9119 | 0.5939 ± 0.0395 | 0.6654 | 1,428–1,428 |
| NSL-KDD | TabNet + SMOTE | 0.9284 | 0.5760 ± 0.0454 | 0.6436 | 1,449–1,449 |
| NSL-KDD | TabNet + k-Means SMOTE | 0.9086 | 0.5882 ± 0.0721 | 0.5915 | 1,449–1,449 |
| NSL-KDD | LightGBM attack-only | 0.9986 | 0.7000 ± 0.0000 | 0.7216 | Không áp dụng |
| CICIDS-2017 | TabNet không resample | 0.6939 | 0.6697 ± 0.1502 | 0.8383 | 1,440–1,575 |
| CICIDS-2017 | TabNet + SMOTE | 0.7196 | 0.7410 ± 0.0780 | 0.8526 | 1,548–1,548 |
| CICIDS-2017 | TabNet + k-Means SMOTE | 0.6454 | 0.6676 ± 0.0418 | 0.7827 | 1,548–1,548 |
| CICIDS-2017 | LightGBM attack-only | 0.9739 | 0.9815 ± 0.0000 | 0.9943 | Không áp dụng |

## Đọc kết quả

- **NSL-KDD:** theo validation, LightGBM attack-only đứng đầu. Theo bảng test mô tả, LightGBM attack-only có macro-F1 cao nhất (0.7000); k-Means SMOTE so với SMOTE: 0.5882 so với 0.5760.
- **CICIDS-2017:** theo validation, LightGBM attack-only đứng đầu. Theo bảng test mô tả, LightGBM attack-only có macro-F1 cao nhất (0.9815); k-Means SMOTE so với SMOTE: 0.6676 so với 0.7410.

| Bộ | Lớp hiếm (support test) | Cấu hình | Recall test mean | F1 test mean |
|---|---|---|---:|---:|
| NSL-KDD | U2R (67) | TabNet không resample | 34.33% | 0.1273 |
| NSL-KDD | U2R (67) | TabNet + SMOTE | 47.76% | 0.1309 |
| NSL-KDD | U2R (67) | TabNet + k-Means SMOTE | 56.72% | 0.3477 |
| NSL-KDD | U2R (67) | LightGBM attack-only | 46.27% | 0.4276 |
| CICIDS-2017 | Infiltration (11) | TabNet không resample | 20.00% | 0.2633 |
| CICIDS-2017 | Infiltration (11) | TabNet + SMOTE | 100.00% | 0.3863 |
| CICIDS-2017 | Infiltration (11) | TabNet + k-Means SMOTE | 100.00% | 0.2293 |
| CICIDS-2017 | Infiltration (11) | LightGBM attack-only | 100.00% | 1.0000 |

Độ lệch chuẩn theo seed trên cùng một split; không phải độ bất định
theo nguồn thu thập. Báo support trước khi kết luận về lớp hiếm. Bảng
test không dùng để chọn lại cấu hình rồi công bố như đánh giá độc lập.

## Fallback thực tế

- NSL-KDD, TabNet + k-Means SMOTE: U2R: 2/5 seed dùng smote.
- CICIDS-2017, TabNet + k-Means SMOTE: Brute Force: 3/5 seed dùng smote, Infiltration: 5/5 seed dùng smote, Web Attack: 4/5 seed dùng smote.

[Xem từng seed](results/e2-matched/e2-matched-runs.csv) ·
[Recall/F1 từng lớp](results/e2-matched/e2-matched-classes.csv) ·
[Confusions, fallback và SHA-256](results/e2-matched/e2-matched-audit.json).
Xem [cách chạy và giới hạn](e2-matched-budget.md).

Bước kế: E3 so hệ hai tầng với các đối chứng đã chốt bằng validation, tính
báo giả và bỏ sót tại ngân sách FPR giống nhau, và bổ sung bằng chứng ngoài
capture. Không kết luận nghiệm thu E3 hay đổi kiến trúc chỉ từ oracle E2.
