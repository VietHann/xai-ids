# CICIDS-2017: Stage 1 kiểm tra theo ngày thu thập
Thử nghiệm bổ sung cho E4, không phải hoàn thành P4. Giữ nguyên LightGBM, 15 biến và quy tắc chọn ngưỡng của nhánh P4; không huấn luyện Stage 2. So sánh với lần chia từng dòng trước chỉ để chẩn đoán, không xem là so sánh có kiểm soát vì phân phối, support và dedup khác.

## Giao thức
- Dùng đủ 8 CSV, SHA-256 trong [kết quả JSON](cicids-day-holdout-results.json). Giữ ngày thu thập bên ngoài ma trận đặc trưng; train, validation và test không trùng ngày trong từng fold.
- Bốn ngày có cả hai lớp làm test lần lượt. Validation là ngày có cả hai lớp kế tiếp theo vòng; ba ngày còn lại là train. Thứ Hai chỉ có Normal nên không làm validation/test độc lập. Đây là đánh giá chuyển ngày, không phải dự báo theo thứ tự thời gian.
- Bỏ trùng cặp đặc trưng+nhãn trong từng split; scaler fit trên train. Chọn ngưỡng 1% chỉ trên validation. Báo lại FNR trên test sau khi loại các dòng có băm vector đặc trưng đã thấy ở train/validation; giữ nguyên ngưỡng. Các fold dùng chung một phần train, không phải bốn ước lượng độc lập.

| Ngày test | Ngày validation | FPR val | FPR test | FNR test | FNR test, vector chưa thấy |
|---|---|---:|---:|---:|---:|
| Thứ Ba | Thứ Tư | 0.998% | 0.709% (1246/175718) | 97.313% (688/707) | 97.585% |
| Thứ Tư | Thứ Năm | 0.690% | 0.027% (48/175992) | 99.996% (72956/72959) | 99.996% |
| Thứ Năm | Thứ Sáu | 0.638% | 0.804% (1277/158925) | 77.586% (135/174) | 79.290% |
| Thứ Sáu | Thứ Ba | 1.000% | 0.582% (1038/178428) | 86.763% (3002/3460) | 82.381% |

**Kết luận:** FPR test dưới 1% ở cả bốn fold, nhưng FNR từ **77,6% đến gần 100%**. Kết quả xấu vẫn còn sau khi bỏ vector đã thấy. Không thể nghiệm thu chỉ vì đạt FPR. Một số nhóm nhãn test vắng mặt ở train; riêng ngân sách 1% không đánh giá được khả năng phát hiện nhóm chưa thấy. Thứ Tư còn bỏ sót 72.956/72.959 dòng tấn công mặc dù nhãn gộp DoS/DDoS có trong train, nên thiếu nhãn không giải thích hết độ lệch.

**Bước kế:** E1 so baseline Stage 1 trên cùng fold và ngân sách FPR, luôn report recall/FNR, từng loại có/vắng trong train, và thêm split chuẩn để đối chiếu. Giữ test cố định, không chọn model/ngưỡng dựa trên bảng này rồi báo lại như test độc lập. Sau đó E2/E3 so Stage 2 và hai tầng, rồi mới E5.

## Chạy lại
```sh
python CICIDS-2017/capture_audit.py --raw-dir PATH_TO_8_CSV --out /tmp/cicids-day-audit.json
python -m pytest -q
```
61 test đạt cục bộ; chạy thành công cả 4 fold trên dữ liệu công khai. Seed 42. Chỉ có mã, tài liệu và số liệu tổng hợp trong commit.
