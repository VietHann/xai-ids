# E4: cờ Stage 2 thiếu tự tin và FNR từng lớp theo FPR

Dùng đủ split NSL-KDD và CICIDS-2017 đã chuẩn bị, năm seed. CICIDS dùng
split theo dòng. Với dòng đã được Stage 1 đánh dấu, confidence là
`max(q_attack_class)` của TabNet. Chọn cutoff từ validation theo ba
mức tải xem lại 10%, 25%, 50%; giữ nguyên sang test và không tách điểm
bằng nhau. Flag chỉ gợi ý xem lại, **không hủy cảnh báo hoặc đổi nhãn**.
Dòng Normal bị đưa qua Stage 1 là báo động giả. Điểm TabNet không phải
xác suất trực tiếp rằng một alert là báo động giả.

| Bộ | Mục tiêu review trên val | Alert test gắn cờ | Precision báo giả | Recall báo giả | Precision nếu lấy ngẫu nhiên (tỷ lệ nền) |
|---|---:|---:|---:|---:|---:|
| nsl-kdd | 10% | 29.52% | 9.62% | 38.00% | 7.20% |
| nsl-kdd | 25% | 51.52% | 9.66% | 64.15% | 7.20% |
| nsl-kdd | 50% | 73.29% | 7.96% | 79.54% | 7.20% |
| cicids-2017 | 10% | 10.27% | 57.05% | 57.69% | 10.14% |
| cicids-2017 | 25% | 25.76% | 34.67% | 87.99% | 10.14% |
| cicids-2017 | 50% | 50.59% | 18.04% | 89.94% | 10.14% |

CICIDS: mức 10% trên validation gần giữ được khối lượng xem lại trên test
(10,27%), thu hồi 57,69% báo giả, precision 57,05%. NSL: cutoff đó đưa
29,52% alert test vào hàng xem lại nhưng precision chỉ 9,62% (nền 7,20%).
Không dùng cutoff chung hoặc bật tự động cho mọi nguồn. Đây là trung bình
qua cùng 5 seed; hàng review không có SLA đã thống nhất.

[Đủ ngưỡng và từng seed](results/e4-review/review-flag.csv) ·
[FNR theo từng lớp tại 6 ngân sách FPR](results/e4-review/rare-gate-sweep.csv) ·
[Báo giả theo loại Stage 2 gán](results/e4-review/false-alarms-by-type.json).

```sh
python Framework/e4_alert_review.py --data-dir DATA --stage1-dir STAGE1   --e2-root E2_RUNS --dataset nsl-kdd --seed 42 --out e4.json
```

Dùng score manifest và checkpoint đã khớp với split; không nạp model
pickle chưa xác minh nguồn. Lặp 5 seed × 2 bộ. Không chốt ngưỡng từ test.
