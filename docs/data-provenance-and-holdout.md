# Nguồn SIMARGL bàn giao và ứng viên test độc lập

## Đã xác minh nguồn nào

| Nguồn | Kết quả |
|---|---|
| Snapshot bàn giao trên GitHub và nhánh làm việc | Loader SIMARGL mong các nhóm `normal-*.csv`, `dos-*.csv`, `portscanning-*.csv` và cột `ALERT`; không thấy các CSV đó hoặc bộ sensor tương ứng trong các cây repo đã kiểm. Snapshot có file test NSL, không phải cả ba bộ dữ liệu hoàn chỉnh. [Loader](../RoEduNet-SIMARGL2021/simargl_preprocessing.py) |
| Thư mục tài liệu bàn giao | Kiểm lại danh sách 5 mục: tài liệu/kế hoạch, không phải thư mục dữ liệu. Chưa có đường dẫn xác minh tới bản sensor hoặc log P0 từng seed trong các mục đã kiểm. |
| Nguồn công bố SIMARGL | [Bài dataset](https://doi.org/10.3390/s21134319) mô tả dữ liệu và dẫn trang dự án; đã đối chiếu [kết quả dự án CORDIS](https://cordis.europa.eu/project/id/833042/results). Chưa xác minh được bản sensor tương thích loader từ các đường công bố này. |
| Nguồn bài XAI-NIDS | [Repo tác giả](https://github.com/ogarreche/XAI_NIDS#how-to-use-the-programs) dẫn đến bản Kaggle. [Archive public đã audit](simargl-public-archive.md) có 4 `dataset-part*.csv`, 40.263.811 dòng và nhãn `LABEL`, không phải schema `ALERT` nói trên. Đổi tên file/chuyển nhãn không xác nhận cùng phiên bản hoặc tái lập P0. |

**Hai đầu vào bàn giao còn thiếu để xác nhận tái lập:** link/phiên bản bản
sensor SIMARGL đã dùng (hoặc manifest đủ để dựng lại từ nguồn công khai)
và log/bảng P0 từng seed, kèm cấu hình split. Thiếu các mục này không chặn
demo NSL hay việc đánh giá trên nguồn public được ghi tên riêng.

## Tập kiểm độc lập: ứng viên CICIDS 2018 cho mô hình CICIDS 2017

[CSE-CIC-IDS2018 tại UNB](https://www.unb.ca/cic/datasets/ids-2018.html)
và [AWS Open Data](https://registry.opendata.aws/cse-cic-ids2018/) là nguồn
xác minh được cho **một đợt thu khác**. Đã đọc có giới hạn header từ một
CSV flow đã xử lý của AWS: 80 cột, có `Timestamp` và `Label`, cả 15 tên
đối chiếu tạm thời đều có với ánh xạ một-một. **Chỉ kiểm tên cột, chưa
kiểm định ngữ nghĩa, từng ngày hay nhãn; chưa có kết quả mô hình.** Tài
liệu [nghiên cứu đối chiếu lỗi hai bản CIC](https://intrusion-detection.distrinet-research.be/CNS2022/index.html)
chỉ ra cần ghi phiên bản và kiểm chất lượng nhãn; dị bản chỉnh sửa không
được gộp với dữ liệu gốc. Không thay thế SIMARGL sensor bằng CICIDS 2018.

| Cột CICIDS 2017 của mô hình | Tên ứng viên ở header CICIDS 2018 |
|---|---|
| Packet Length Std | Pkt Len Std |
| Total Length of Bwd Packets | TotLen Bwd Pkts |
| Subflow Bwd Bytes | Subflow Bwd Byts |
| Destination Port | Dst Port |
| Packet Length Variance | Pkt Len Var |
| Bwd Packet Length Mean | Bwd Pkt Len Mean |
| Avg Bwd Segment Size | Bwd Seg Size Avg |
| Bwd Packet Length Max | Bwd Pkt Len Max |
| Init_Win_bytes_backward | Init Bwd Win Byts |
| Total Length of Fwd Packets | TotLen Fwd Pkts |
| Subflow Fwd Bytes | Subflow Fwd Byts |
| Init_Win_bytes_forward | Init Fwd Win Byts |
| Average Packet Size | Pkt Size Avg |
| Packet Length Mean | Pkt Len Mean |
| Max Packet Length | Pkt Len Max |

### Điều kiện trước khi chấm

1. Xác định cùng ngữ nghĩa, đơn vị, chiều gói, giá trị sentinel và phiên
   bản công cụ xuất cho từng cột. Chỉ kiểm header không đủ. Nếu còn cột
   mơ hồ, không áp trực tiếp checkpoint 15 cột. Một mô hình tập con cần
   được train/tune lại chỉ từ CICIDS 2017 và ghi là một protocol mới.
2. Chốt trước version, files, nhóm theo capture/ngày, mapping nhị phân
   Normal/Attack và support. Giữ timestamp/capture làm metadata, không
   làm đặc trưng dự đoán. Báo giá trị lỗi, nhãn không ánh xạ, vector trùng
   hoặc nhãn mơ hồ; đánh giá cả vector chưa thấy mà không đổi cutoff.
3. Khóa mô hình, scaler từ train và ngưỡng chỉ chọn trên validation 2017.
   Chấm dữ liệu 2018 một lần sau khi đã chốt protocol. Báo FP/Normal,
   FN/Attack và coverage theo nhóm, không dùng các bảng test đã xem hoặc
   kết quả 2018 để chọn lại ngưỡng. Chỉ gọi là đánh giá chuyển nguồn
   benchmark, không gọi là chứng nhận production.

[Kiểm ngữ nghĩa và định lượng trên các prefix](cicids-cross-version-preflight.md): chưa nạp checkpoint vì chưa xác nhận tương thích chính xác.
