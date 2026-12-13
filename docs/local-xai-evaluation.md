# Đánh giá giải thích trên máy local

## Kết quả phát hiện trước giải thích

`detect-and-explain` có tùy chọn `--detections-json`. CLI ghi một JSON
quyết định hoàn chỉnh bằng đổi tên nguyên tử sau khi chạy cổng LightGBM và
phân loại TabNet, trước khi nạp background và chạy XAI. Mỗi cảnh báo được
chọn giải thích có trạng thái `pending` trong tệp này. JSON và HTML cuối
ghi giải thích kèm cùng ID và giữ nhất quán điểm, ngưỡng, lớp và cờ review.
Tiến trình gọi có thể đọc JSON sớm trong lúc CLI còn thực thi. Một batch
dùng một tiến trình inference, hiện chưa có hàng đợi dài hạn hoặc SLA tải
đồng thời.

TreeSHAP trong CLI giải thích raw margin và dùng tree-path-dependent cover
đã học từ train; phép kiểm mới với interventional TreeSHAP phát hiện sai
lệch additivity 0,186 raw-margin ở một dòng NSL có giá trị cực đoan, nên
không dùng cấu hình đó. Additivity được kiểm cho từng dòng. LIME dùng các
dòng train gốc chưa resample làm nền. TabNet masks ghi độ chọn đặc trưng
không dấu, LIME tầng 2 nhắm vào lớp TabNet dự đoán. Giá trị đặc trưng ghi
ở không gian đã biến đổi. Thiết lập TreeSHAP hiện tại tương thích với bản
census E5 đã công bố.

Ví dụ chạy trên CSV thật đã tách cột nhãn từ kịch bản demo, sau khi dựng
bundle đã được kiểm:

```sh
scripts/local.sh run python Framework/benchmark_local_xai.py \
  --dataset nsl-kdd --bundle /work/nsl-seed42 \
  --input-csv /work/nsl-seed42-demo/mixed.csv \
  --out /work/nsl-seed42-timing.json --threads 2 --repeats 3 --max-explained 2
```

Benchmark đảo thứ tự hai chế độ theo vòng lặp, chạy mỗi batch trong một
tiến trình mới, đối chiếu quyết định giữa các chế độ và giữa JSON sớm/cuối.
Thời gian tới JSON sớm gồm khởi chạy, xác minh bundle, load mô hình và I/O.
Độ phân giải quan sát tệp khoảng 10 ms. Runtime từng tầng và runtime XAI
được ghi riêng. Throughput là số dòng của batch chia thời gian quan sát
được JSON sớm, bao gồm chi phí khởi động. Kết quả demo có số dòng rất nhỏ
và không đo tranh chấp tài nguyên giữa các yêu cầu đồng thời.

## Giải thích toàn cục theo lớp

```sh
scripts/local.sh run python Framework/e5_global_xai.py \
  --dataset nsl-kdd --bundle /work/nsl-seed42 \
  --out /work/nsl-seed42-global.json
```

Công cụ đánh giá test đã khóa trong bundle. TreeSHAP toàn cục báo trung
bình trị tuyệt đối và trung bình có dấu, theo lớp thật cho cả tập và riêng
tập được phát cảnh báo. TabNet masks tổng hợp riêng theo lớp thật và lớp
dự đoán trên dòng qua cổng. Báo support từng nhóm, sai số additivity tối
đa, tên đặc trưng tham chiếu có trong schema và giao top-5 với bảng 11–12
bài XAI-IDS 2024. Cấu hình dùng tree-path cover từ train để giữ tính cộng
được trên mẫu cực đoan. Các alias CICIDS đã sửa theo cùng ý nghĩa cột, gồm
`Init_Win_bytes_forward`, `Init_Win_bytes_backward`, `Total Length of Fwd Packets`
và lỗi đánh máy `Packed Length Std`. Đây là đối chiếu mô tả giữa các
mô hình, split, đặc trưng khác nhau. KernelSHAP toàn cục cho TabNet và
đối chiếu bảng 10 của SIMARGL vẫn là phần mở.

## Xuất lại bảng và hình từ artifact đã công bố

```sh
scripts/local.sh run python Framework/report_research.py --out /work/verified-archive-report
```

Công cụ kiểm số seed từng nhóm, đối chiếu support và số bỏ sót, tái kiểm
FPR/FNR E3 từ confusion counts và so confusion matrices với bảng theo
lớp. Kết quả gồm bảng mean/SD E1–E3, confusion CSV, heatmap E3 và đường
FPR/FNR theo lớp E4. Đây là phép kiểm tổng hợp trên artifact lưu Git.
