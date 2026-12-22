# E2/E3 chạy lại với TabNet và k-Means SMOTE đã tuning (21–22/12/2026)

Hai bước tuning trên validation (seed 42) được đưa vào toàn bộ ma trận:
- TabNet: cấu hình tốt nhất từ [giao thức tuning TabNet](tabnet-tuning-protocol.md)
  (NSL: n_d=n_a=16, n_steps=3, lambda=1e-4, lr=2e-2; CIC: n_d=n_a=32, n_steps=5, lambda=1e-4, lr=2e-2).
- k-Means SMOTE: clusters=200, k_neighbors=2 cho cả hai bộ, từ [tuning k-Means SMOTE](tabnet-tuning-protocol.md#tuning-k-means-smote-21122026-seed-42).

Toàn bộ chạy trên CPU (Docker cục bộ, 8 lõi), vì giao thức yêu cầu CPU để tái lập. GPU chỉ dùng cho bước tuning trên Colab T4.

Cột "trước tuning" lấy từ lượt cấu hình mặc định ngày 22/12/2026, cùng môi trường với lượt tuning: TabNet một tầng không được tuning và cho đúng cùng số ở hai lượt. Bản trước đây so với lượt 09/12/2026, lượt có số TabNet không tái lập được, nhiều khả năng do môi trường đã đổi ([đối chiếu](results/colab-full-replay-20261222.md)).

## Điều kiện chạy

- Lưới E2 đầy đủ: 2 bộ × 4 cấu hình × 5 seed = 40 lượt, 0 lỗi.
- Ngân sách bước TabNet giữ nguyên như E2 gốc: NSL 1.428 / 1.449, CIC 1.575 / 1.548.
- Manifest và binding của mỗi lượt ghi cấu hình đã tuning, nên không lẫn với receipt cũ.
- Thư mục output mới: `e2-tuned-20261221`. Receipt cũ không bị ghi đè.
- E3 dùng cùng thư mục E2 mới, 30 lượt (2 bộ × 3 loại × 5 seed). Gate Stage 1 là LightGBM như cũ.

## Kết quả E2 (Macro-F1 test, mean ± SD trên 5 seed)

| Bộ | Cấu hình | Trước tuning | Sau tuning | Thay đổi |
|---|---|---:|---:|---:|
| NSL-KDD | TabNet không resample | 0,6115 ± 0,0240 | 0,5822 ± 0,0573 | −0,029 |
| NSL-KDD | TabNet + SMOTE | 0,5732 ± 0,0515 | 0,5632 ± 0,0343 | −0,010 |
| NSL-KDD | TabNet + k-Means SMOTE | 0,5845 ± 0,0938 | 0,6046 ± 0,0522 | +0,020 |
| NSL-KDD | LightGBM attack-only | 0,7000 | 0,7000 | 0 (không tuning) |
| CICIDS-2017 | TabNet không resample | 0,7345 ± 0,1030 | 0,6524 ± 0,0904 | −0,082 |
| CICIDS-2017 | TabNet + SMOTE | 0,7532 ± 0,1225 | 0,7726 ± 0,0734 | +0,019 |
| CICIDS-2017 | TabNet + k-Means SMOTE | 0,7124 ± 0,0668 | 0,7158 ± 0,1021 | +0,003 |
| CICIDS-2017 | LightGBM attack-only | 0,9815 | 0,9815 | 0 (không tuning) |

Số liệu chi tiết từng lượt: [docs/results/e2-tuned-20261221/runs.csv](results/e2-tuned-20261221/runs.csv),
receipt đầy đủ [summary.json](results/e2-tuned-20261221/summary.json).

## Kết quả E3 end-to-end (test, mean ± SD trên 5 seed)

Ngưỡng được chọn trên validation với mục tiêu FPR 1%, như E3 gốc. FPR test của gate không đổi so với bản cũ
vì Stage 1 không thay đổi.

| Bộ | Hệ thống | Macro-F1 trước | Macro-F1 sau | FNR test sau | FPR test sau |
|---|---|---:|---:|---:|---:|
| NSL-KDD | Hai tầng + TabNet k-Means SMOTE | 0,6167 ± 0,0541 | 0,6392 ± 0,0328 | 17,62% | 8,44% |
| NSL-KDD | Hai tầng + LightGBM | 0,6753 | 0,6753 | 17,62% | 8,44% |
| NSL-KDD | LightGBM một tầng | 0,7106 | 0,7106 | 17,67% | 4,13% |
| NSL-KDD | TabNet một tầng, không resample | 0,5086 ± 0,0233 | 0,5086 ± 0,0233 | 35,11% | 4,45% |
| CICIDS-2017 | Hai tầng + TabNet k-Means SMOTE | 0,5406 ± 0,0356 | 0,5563 ± 0,0710 | 0,01% | 1,03% |
| CICIDS-2017 | Hai tầng + LightGBM | 0,6000 | 0,6000 | 0,01% | 1,03% |
| CICIDS-2017 | LightGBM một tầng | 0,6447 | 0,6447 | 0,01% | 0,99% |
| CICIDS-2017 | TabNet một tầng, không resample | 0,3240 ± 0,0380 | 0,3240 ± 0,0380 | 4,55% | 0,95% |

Receipt từng seed: [docs/results/e3-tuned-20261221/](results/e3-tuned-20261221/) (30 file audit JSON và script chạy).

## Đọc đúng kết quả

- **Tuning có giúp không?** Không đồng đều. TabNet k-Means SMOTE tăng +0,020 trên NSL và gần như không đổi trên CIC (+0,003). TabNet SMOTE tăng trên CIC (+0,019) nhưng giảm nhẹ trên NSL. Không resample giảm trên cả hai bộ, rõ nhất trên CIC (−0,082). Với 5 seed, chênh lệch thường nằm trong khoảng SD, nên không có cơ sở kết luận tuning cải thiện.
- **So trong cùng bản đã tuning:** k-Means SMOTE cao hơn không resample +0,022 (NSL) và +0,063 (CIC). Trên CIC, SMOTE thường (0,7726) cao hơn k-Means SMOTE (0,7158).
- **LightGBM vẫn cao hơn TabNet trên E2 và E3 ở cả hai bộ.** Macro-F1 end-to-end của hai tầng TabNet thấp hơn LightGBM một tầng trên cả hai bộ, và thấp hơn hai tầng dùng LightGBM làm Stage 2.
- **Tuning chỉ dùng seed 42, validation.** Các seed 43–46 không được dùng để chọn cấu hình, nhưng vẫn cùng một split dữ liệu. Phương sai giữa seed của CIC vẫn lớn (SD tới 0,10).
- **CIC là chia theo dòng, không phải holdout theo ngày.** Số liệu này không chứng minh chất lượng khi chuyển capture.

## Giới hạn

- TabNet được tuning với `resample=none`, rồi cố định khi tuning bộ lấy mẫu. Không có tuning kết hợp.
- k-Means SMOTE trên NSL có lỗi cụm (lớp U2R) và chuyển sang SMOTE dự phòng ở cấu hình 50 cụm. Nhật ký nằm trong receipt tuning.
- Kết quả E2 CIC có thể phụ thuộc vào chia ngẫu nhiên theo dòng.
- Chưa có holdout độc lập hay E6 đầy đủ. Các mục đó vẫn bị chặn như trong [sổ đóng dự án](closeout-20261221.md).
