# E2: so sánh theo ngân sách cập nhật gần bằng nhau
Đối chứng Stage 2 oracle trên NSL-KDD và CICIDS-2017, cùng split và nhãn từ
metadata, không lấy mẫu bớt. Chỉ đánh giá trên các dòng tấn công thật.
CICIDS là split chia theo dòng, không phải test theo ngày. Chạy 4 cấu hình
mỗi bộ × 5 seed = 40 lượt; giữ LightGBM attack-only làm đối chứng riêng.

| Bộ dữ liệu | TabNet không resample (bước tối đa) | TabNet có SMOTE/k-Means SMOTE (bước tối đa) |
|---|---:|---:|
| NSL-KDD | 1.428 | 1.449 |
| CICIDS-2017 | 1.575 | 1.548 |

TabNet dùng batch 1.024, bỏ batch cuối thiếu mẫu. Chọn số epoch nguyên dưới
trần 1.600 bước sao cho ngân sách lệch tối đa 2% trong từng bộ. Early stopping
vẫn dựa trên val attack-only, patience xấp xỉ 600 bước; số cập nhật thực tế
có thể khác nếu dừng sớm, và nhịp kiểm tra validation theo epoch không hoàn
toàn giống nhau. Báo cả trần kế hoạch lẫn số bước ước lượng thực chạy.
Không cố ép LightGBM theo ngân sách cập nhật của mạng neural.

```sh
python Framework/e2_budget_matrix.py --nsl-kdd PREPARED_NSL \
 --cicids-2017 PREPARED_CICIDS --out e2-matched --workers 4 --threads-per-worker 2
```

Runner dùng manifest hash code/data/cấu hình và marker từng lượt để chạy tiếp
sau gián đoạn. Chỉ chạy một launcher trên cùng output. Runner ghi local
per-run logs, mô hình và kết quả; không commit dữ liệu hay model lên GitHub.
Đọc kết quả pilot cũ ở [E2 oracle pilot](e2-oracle-pilot.md). Điều kiện đúng ở
đây là đối chiếu một giao thức huấn luyện rõ ràng, không tự động chọn mô hình
hoặc khẳng định tốt hơn trên lưu lượng chưa từng thấy.

[Kết quả đầy đủ 40/40 lượt](e2-matched-results.md).
