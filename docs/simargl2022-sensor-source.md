# Xác minh nguồn sensor SIMARGL2022

Ngày 13/12/2026, kiểm chứng nguồn CSV được script bàn giao gọi tên. H2020
SIMARGL công bố `h2020simargl/simargl2022`, dataset ID `2173090`, v1,
CC BY 4.0. [Trang dữ liệu](https://www.kaggle.com/datasets/h2020simargl/simargl2022) ·
[Metadata](https://www.kaggle.com/api/v1/datasets/view/h2020simargl/simargl2022) ·
[Danh mục file](https://www.kaggle.com/api/v1/datasets/list/h2020simargl/simargl2022).

## Kiểm nội dung gốc

- ZIP tải qua API công khai với `datasetVersionNumber=1` có **642.294.900 byte**,
  SHA-256 `de5be9bf4f830472b829fc506769c14acc669c3d8a3e320e07f0363e5fc33a1a`.
  Tổng kích thước CSV giải nén là **4.786.712.457 byte**, bằng metadata của
  publisher. Toàn bộ 20 tên tệp khớp chính xác danh mục trong
  [`ADA_final.py`](../RoEduNet-SIMARGL2021/legacy/ADA_final.py).
- Mỗi thành viên được đọc tới EOF để ZIP kiểm CRC-32 và cùng lúc tính SHA-256.
  Sau đó `csv.reader` đếm toàn bộ bản ghi, đối chiếu từng dòng với số trường
  header và thống kê `ALERT` theo tệp. Mọi tệp chứa các trường hai bộ đặc
  trưng của loader, có 31 hoặc 32 trường. `ALERT` thực tế là `None`, `Denial
  of Service`, `Port Scanning` hoặc `Malware` theo đúng nhóm tên tệp. Tệp
  Malware chứa **571 dòng**, khớp ghi chú trong kế hoạch hai tầng.
- [Manifest công bố](results/simargl2022-sensor-inventory.json) chỉ lưu số đếm,
  ngày theo tên, checksum và kích thước. CSV và ZIP lưu ngoài repo tại local.

| Ngày chụp | Normal | DoS | Port Scanning | Malware |
|---|---:|---:|---:|---:|
| 15/03/2022 | 1.316.832 | 51.054 | 1.658.370 | 0 |
| 16/03/2022 | 1.448.637 | 24.422 | 1.754.219 | 0 |
| 17/03/2022 | 4.502.798 | 1.286.188 | 198 | 0 |
| 18/03/2022 | 9.588.222 | 2.573.974 | 396 | 0 |
| 19/03/2022 | 1.661.764 | 1.297.004 | 465.907 | 0 |
| 20/03/2022 | 1.033.881 | 1.192.519 | 291.302 | 0 |
| 25/03/2022 | 0 | 0 | 0 | 571 |
| **Tổng** | **19.552.134** | **6.425.161** | **4.170.392** | **571** |

Tổng ba lớp là **30.147.687 dòng thô**. Đề cương trang PDF 7 ghi
**RoEduNet-SIMARGL2021**, với archive public bốn phần dùng `LABEL` và
40.263.811 dòng. Bảng 5 của bài XAI-IDS 2024 ghi 31.433.875 mẫu và
29 đặc trưng. Cả ba dấu hiệu định danh được lưu riêng. Lượt mới trên 2022
trả lời câu hỏi về nguồn sensor trong code bàn giao. Phạm vi được chốt
ngày 13/12/2026 giữ nguyên bản 2021 trong mẫu số E1 và báo 2022 riêng.
[Audit bản 2021](simargl-public-archive.md) ·
[Bài XAI-IDS 2024](https://doi.org/10.3390/app14104170).

## Kiểm loader bàn giao trên máy local

Chạy lại preprocessor từ `fab72c7`, top, split theo dòng seed 42 và
`oversample=none`. Cả 19 tệp đọc thành công. Sau bỏ trùng còn 2.064.194
dòng và 18 đặc trưng sau one-hot, chia 1.238.515 train, 206.420 validation,
619.259 test. Có 1.010 dòng trùng vector nhưng khác nhãn. Support train
là 1.233.791 Normal, 4.606 DoS và 118 Port Scanning, khớp các số trong
mục 5 của `TWO_STAGE_PLAN.md`. Lượt chuẩn bị native Intel mất 160,24 giây,
RSS cực đại 1,26 GiB. Đây là kiểm thử preprocessing và dữ liệu đầu vào.

## Lệnh chuẩn bị dữ liệu phiên bản đã xác minh

```sh
python RoEduNet-SIMARGL2021/simargl_preprocessing.py \
  --source simargl2022-v1 --raw-dir "$SIMARGL2022_RAW" \
  --output-dir "$SIMARGL2022_PREPARED" --features top
```

Mặc định `--source simargl2022-v1` áp dụng holdout theo ngày và kiểm SHA-256
theo manifest. Chỉ định `--split-mode row` để dùng giao thức chia dòng.
Khi chấm E1 bổ sung, dùng `Framework/e1_matrix.py --simargl2022` và lưu
output riêng. Từng run ghi FNR và support theo loại tấn công, còn `classes.csv`
tổng hợp qua seed.

## Giao thức 2022 đăng ký trước khi chấm

1. **Đối chiếu đường chạy cũ.** Dùng đầy đủ 19 tệp ba lớp, bộ top và cấu
   hình chia dòng seed 42. Đo số mẫu sau loại trùng, lặp vector giữa split
   và xung đột nhãn. Dùng để kiểm loader và độ nhạy theo protocol, tránh
   so trực tiếp kết quả với các số P0 lịch sử đang thiếu log từng seed.
2. **Holdout theo ngày.** Đưa cả nhóm 15–18/03 vào train, 19/03 vào
   validation và 20/03 vào test. Ngày 18 có hai tệp Normal và cả hai ở
   train. Ngày 25 có riêng Malware nên giữ ngoài phạm vi ba lớp. Metadata
   ngày, file, IP, port và flow ID không làm đầu vào.
3. **Kiểm lặp trên biểu diễn đầu vào.** Trong từng split giữ một dòng
   cho mỗi cặp vector đặc trưng và nhãn. Loại khỏi validation mọi vector
   đã xuất hiện ở train, và khỏi test mọi vector đã xuất hiện ở train
   hoặc validation gốc, bất kể nhãn. Báo support theo lớp và số vector
   xung đột nhãn ở từng split. Nếu thiếu lớp sau kiểm, báo giới hạn phạm
   vi và giữ nguyên ngày đã đăng ký.
4. **Chạy ma trận.** Fit scaler, encoder, classifier chỉ từ train, dùng
   validation chọn ngưỡng cùng ngân sách FPR 1%, đánh giá nguyên test
   đã khóa. Dùng cùng split và seed mô hình 42–46 cho bảy baseline. Ghi
   FNR mỗi lớp, support, số FP/FN, F1, AUC và thời gian. Dữ liệu của Bảng
   10 bài XAI-IDS là đối chiếu RQ5 có ghi chú phiên bản, không dùng để chọn
   ngưỡng hoặc xếp hạng lại test.
5. **Tài nguyên.** Lưu CSV, dữ liệu prepared và checkpoint riêng. Khởi
   chạy tối đa một tiến trình train, giới hạn 2 luồng trên VM khoảng 7,8
   GiB, đo riêng KNN và SVM trước khi ước lượng thời gian 35 lượt. Giới
   hạn số dòng chỉ dùng khi đo thử và ghi riêng khỏi ma trận đầy đủ.

## Kết quả holdout theo ngày

Ma trận SIMARGL2022 v1 hoàn tất **35/35 lượt** (7 baseline × seed 42–46)
ngày 15/12/2026 trên Colab T4. Split giữ 15–18/03 cho train, 19/03 cho
validation, 20/03 cho test; không giới hạn dòng. Sau loại vector lặp giữa
capture, validation có 165.238 Normal, 0 DoS, 15 Port Scanning; test có
68.683 Normal, 0 DoS, 14 Port Scanning. Báo cáo FPR, FNR, AP, thời gian,
per-class support và artifact từng seed ở [kết quả E1 riêng](simargl2022-e1-capture-day.md).

KNN bắt được cả 14 Port Scanning với FPR 0,098% nhưng inference hết test
mất trung bình 627 giây. LightGBM và Random Forest cũng bắt được 14/14,
với FPR test lần lượt 1,378% và 1,431%. Không có DoS để đánh giá; 14 mẫu
Port Scanning không đủ để khẳng định hiệu quả chuyển capture. Ma trận này
không thay đổi mẫu số E1 SIMARGL2021 public-LABEL.
