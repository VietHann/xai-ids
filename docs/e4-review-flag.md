# E4: cờ Stage 2 thiếu tự tin và FNR từng lớp theo FPR

Số liệu từ lượt chạy 22/12/2026; bản 09/12/2026 ở [results/e4-review/](results/e4-review/review-flag.csv), [lý do thay](results/colab-full-replay-20261222.md). Dùng đủ split NSL-KDD và CICIDS-2017 đã chuẩn bị, năm seed. CICIDS dùng
split theo dòng. Với dòng đã được Stage 1 đánh dấu, confidence là
`max(q_attack_class)` của TabNet. Chọn cutoff từ validation theo ba
mức tải xem lại 10%, 25%, 50%; giữ nguyên sang test và không tách điểm
bằng nhau. Flag chỉ gợi ý xem lại, **không hủy cảnh báo hoặc đổi nhãn**.
Dòng Normal bị đưa qua Stage 1 là báo động giả. Điểm TabNet không phải
xác suất trực tiếp rằng một alert là báo động giả.

| Bộ | Mục tiêu review trên val | Alert test gắn cờ | Precision báo giả | Recall báo giả | Precision nếu lấy ngẫu nhiên (tỷ lệ nền) |
|---|---:|---:|---:|---:|---:|
| nsl-kdd | 10% | 29.62% | 13.00% | 51.49% | 7.20% |
| nsl-kdd | 25% | 44.98% | 10.42% | 63.41% | 7.20% |
| nsl-kdd | 50% | 68.52% | 7.97% | 75.56% | 7.20% |
| cicids-2017 | 10% | 10.31% | 56.70% | 57.55% | 10.14% |
| cicids-2017 | 25% | 25.49% | 35.84% | 90.03% | 10.14% |
| cicids-2017 | 50% | 50.45% | 19.08% | 94.86% | 10.14% |

CICIDS: mức 10% trên validation gần giữ được khối lượng xem lại trên test
(10,31%), thu hồi 57,55% báo giả, precision 56,70%. NSL: cutoff đó đưa
29,62% alert test vào hàng xem lại nhưng precision chỉ 13,00% (nền 7,20%).
Không dùng cutoff chung hoặc bật tự động cho mọi nguồn. Đây là trung bình
qua cùng 5 seed; hàng review không có SLA đã thống nhất.

[Đủ ngưỡng và từng seed](results/e4-review-20261222/review-flag.csv) ·
[FNR theo từng lớp tại 6 ngân sách FPR](results/e4-review-20261222/rare-gate-sweep.csv) ·
[Báo giả theo loại Stage 2 gán](results/e4-review-20261222/false-alarms-by-type.json).

```sh
python Framework/e4_alert_review.py --data-dir DATA --stage1-dir STAGE1   --e2-root E2_RUNS --dataset nsl-kdd --seed 42 --out e4.json
```

Dùng score manifest và checkpoint đã khớp với split; không nạp model
pickle chưa xác minh nguồn. Lặp 5 seed × 2 bộ. Không chốt ngưỡng từ test.
