# E3: kết quả end-to-end

Số liệu từ lượt chạy ngày 22/12/2026. Bản 09/12/2026 ở [results/e3-matched/](results/e3-matched/metrics.csv); số TabNet của bản đó không tái lập được, xem [đối chiếu](results/colab-full-replay-20261222.md).

40 báo cáo hệ thống: 4 cấu hình × 5 seeds × 2 bộ, toàn bộ split đã chuẩn bị.
Ngưỡng được chọn riêng cho từng hệ trên validation cùng mục tiêu 1%; giữ
nguyên sang test. Hai cấu hình hai tầng chia sẻ cùng Stage 1. CICIDS là
chia theo dòng, không phải holdout ngày. TabNet một tầng là đối chứng
không resample; cấu hình k-Means SMOTE một tầng chỉ có ở pilot cũ.

| Bộ | Hệ thống | FPR val mean | FPR test mean ± SD | FNR test mean ± SD | Macro-F1 test mean ± SD |
|---|---|---:|---:|---:|---:|
| NSL-KDD | Hai tầng + TabNet k-Means SMOTE | 0.995% | 8.444% ± 0.000% | 17.619% ± 0.000% | 0.6167 ± 0.0541 |
| NSL-KDD | Hai tầng + LightGBM attack-only | 0.995% | 8.444% ± 0.000% | 17.619% ± 0.000% | 0.6753 ± 0.0000 |
| NSL-KDD | LightGBM một tầng | 0.995% | 4.129% ± 0.000% | 17.673% ± 0.000% | 0.7106 ± 0.0000 |
| NSL-KDD | TabNet một tầng, không resample | 0.992% | 4.451% ± 1.784% | 35.106% ± 2.367% | 0.5086 ± 0.0233 |
| CICIDS-2017 | Hai tầng + TabNet k-Means SMOTE | 0.999% | 1.028% ± 0.019% | 0.008% ± 0.004% | 0.5406 ± 0.0356 |
| CICIDS-2017 | Hai tầng + LightGBM attack-only | 0.999% | 1.028% ± 0.019% | 0.008% ± 0.004% | 0.6000 ± 0.0030 |
| CICIDS-2017 | LightGBM một tầng | 0.998% | 0.990% ± 0.013% | 0.008% ± 0.002% | 0.6447 ± 0.0093 |
| CICIDS-2017 | TabNet một tầng, không resample | 0.999% | 0.954% ± 0.014% | 4.551% ± 0.787% | 0.3240 ± 0.0380 |

## Đọc đúng kết quả

- **NSL-KDD:** chênh macro-F1 theo cặp seed khi thay Step 2 bằng LightGBM: +0.0586 (SD 0.0541). Recall end-to-end U2R: hai tầng TabNet 39.70%, hai tầng LightGBM 40.30%. Hai cấu hình dùng chung gate nên số báo giả và bỏ sót nhị phân phải giống nhau.
- **CICIDS-2017:** chênh macro-F1 theo cặp seed khi thay Step 2 bằng LightGBM: +0.0593 (SD 0.0358). Recall end-to-end Infiltration: hai tầng TabNet 100.00%, hai tầng LightGBM 100.00%. Hai cấu hình dùng chung gate nên số báo giả và bỏ sót nhị phân phải giống nhau.

Đây là FPR test quan sát, không ép bằng nhau bằng cách chọn lại ngưỡng
trên test. Không xếp hạng chỉ theo macro-F1 nếu điểm vận hành khác nhau.
Kết quả Stage 2 tốt hơn không thể cứu các mẫu mà gate Stage 1 đã bỏ.
Các số này chưa chứng minh chất lượng khi chuyển capture; xem thêm thử
[giữ riêng ngày](cicids-day-holdout.md). Khoảng biến thiên là SD theo seed
cùng split, không phải độ bất định theo nguồn thu thập.

[Chỉ số mỗi seed](results/e3-matched-20261222/metrics.csv) ·
[Hỗ trợ từng lớp](results/e3-matched-20261222/classes.csv) ·
[Confusions và fingerprints](results/e3-matched-20261222/audit.json) ·
[Giao thức](e3-matched-fpr.md).
