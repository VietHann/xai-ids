# Core pilot: CSV đặc trưng chưa chuẩn hóa CICIDS-2017

Cho phép E5 nhận **15 cột top của CICIDS-2017 trước chuẩn hóa**. Không cần
tự scale trước khi đưa CSV vào demo. Đây là đặc trưng flow dạng bảng, **không
phải PCAP hoặc đầu vào mạng trực tiếp**. Schema theo [bộ 15 cột của
preprocessor](../CICIDS-2017/cicids_preprocessing.py), không nhận tên viết
tắt/phiên bản CICIDS 2018.

Header cần đúng tên (có thể đổi thứ tự). Tùy chọn cột `alert_id` duy nhất
khi chỉ định `--id-column alert_id`. Không kèm nhãn, timestamp hoặc cột
thừa. Cột thiếu/trùng, dòng lệch độ dài, ô không phải số, NaN/Inf và
overflow bị từ chối. Kiểm kiểu không có nghĩa mỗi giá trị đã được xác thực
về mặt nghiệp vụ mạng.

## Export scaler và demo

Dùng split đầy đủ không resample đã chuẩn bị từ 8 CSV gốc, và checkpoint
E2/E3 tin cậy từ cùng split. Exporter chạy lại đúng loader, dedup và chia
theo dòng; fit MaxAbs **chỉ trên train**. JSON thuần lưu scale, thứ tự và
hash của metadata/ma trận/nhãn train. Nếu replay không khớp tuyệt đối từng
ma trận và nhãn train/val/test, exporter không xuất spec. Khi suy luận,
đối chiếu với manifest E2 và Stage 1 trước khi dùng các artifact đã được
xác minh. Không tải pickle hoặc model từ nguồn không tin cậy.

```sh
python Framework/cic_csv_transform.py --raw-dir /path/to/8-cicids2017-csvs \
  --prepared-dir /path/to/prepared --out cic2017-transform.json

python Framework/e5_explain_alerts.py --dataset cicids-2017 --seed 42 \
  --prepared-dir /path/to/prepared --stage1-dir /path/to/stage1/seed42 \
  --e2-root /path/to/e2-runs --input-csv ./cic2017-features.csv \
  --cic-transform-spec ./cic2017-transform.json --max-explained 2 \
  --out-json ./demo/alerts.json --out-html ./demo/alerts.html
```

Không đổi trọng số/threshold hoặc thêm Stage 2 khi không có cảnh báo.
Lệnh vẫn hỗ trợ CSV đã biến đổi nếu không truyền spec. Số liệu ở đây
đánh giá khả năng tái sử dụng pipeline, không đánh giá mô hình chuyển
ngày hay khả năng chạy trên 2018.

## Kiểm chứng

- Tái tạo **925.918 dòng sau lọc/dedup**, gồm 555.550 train, 92.592 validation
  và 277.776 test. Replayed feature và nhãn cả ba split khớp tuyệt đối.
- Xuất rồi đọc lại toàn bộ **277.776 dòng CSV test**: ma trận float32 và
  xác suất LightGBM khớp từng phần tử với artifact đã lưu. Ngưỡng cũ cho
  đúng 25.827 cảnh báo và 251.949 dòng không qua gate. Đây là số route,
  không phải số phát hiện đúng.
- Hai cảnh báo demo có đủ JSON/HTML, 2 dòng không cảnh báo trong tệp
  riêng không tải TabNet. Demo dùng header đảo thứ tự để kiểm tên cột.
  **130 test đạt.** [Số liệu tổng hợp](results/core-cicids-raw-csv.json).

Xem [CLI tự train và detect CICIDS](core-cicids-reproduce.md) để chạy
từ đầu. Chưa đo mô hình trên tập độc lập.
