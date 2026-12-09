# SIMARGL: kiểm dữ liệu public trước khi train E1 đầy đủ

Đề án ưu tiên Stage 1 và XAI trên SIMARGL; không tự mở rộng Stage 2 sang bộ này.
[Hồ sơ thực nghiệm](experiment-plan.md) phân biệt nguồn public chuyển schema
với dữ liệu sensor CSV mà code bàn giao mong đợi.

## Nguồn và khác biệt schema

[Bài giới thiệu dữ liệu gốc](https://doi.org/10.3390/s21134319) mô tả
6.570.058 flow Normal và 5.637.815 flow bất thường. Hai file đầu của bản
public đang kiểm có đúng các tổng đó; bốn file của bản này là phạm vi
lớn hơn. Đây là đối chiếu số lượng và tên nhãn, **không chứng minh hai
bản có cùng dữ liệu từng dòng hoặc cùng phiên bản**. Bản audit công bố
SHA-256 của archive để tránh trộn phiên bản giữa các lượt.

Bốn thành viên `dataset-part*.csv` chứa `LABEL` chi tiết và hỗn hợp nhãn.
[Loader bàn giao](../RoEduNet-SIMARGL2021/simargl_preprocessing.py) mong
`normal-*.csv`, `dos-*.csv`, `portscanning-*.csv` cùng `ALERT`; không đọc
trực tiếp schema này. Không đổi tên toàn file theo một nhãn hoặc để
nhãn không biết tự rơi về Normal. Mapping tám giá trị raw sang ba nhóm
nằm trong mã audit và JSON; giá trị khác hoặc thiếu làm audit dừng.
[105 lượt pilot](e1-stage1-pilot.md) dùng bản đã lấy mẫu/chuyển schema,
không phải phép đo cả archive.

## Kiểm tra chạy được

```sh
python RoEduNet-SIMARGL2021/public_archive_audit.py \
  --archive /path/to/simargl.zip \
  --work /tmp/simargl-audit-private --out /tmp/simargl-aggregate.json
```

Đọc lần lượt từng thành viên trong ZIP, 250.000 dòng mỗi chunk, không bung
10 GB CSV hoặc chuyển toàn bộ dữ liệu thành DataFrame. Fingerprint 64 bit
của 12 trường top **trước** scaler/one-hot chỉ dùng thống kê, gồm numeric
cast về float32 theo loader hiện tại và `PROTOCOL_MAP` chuẩn hoá khoảng
trắng. Số dòng còn lại trong phần overlap là số vector phân biệt theo từng
nhãn, không phải số quan sát độc lập. Checkpoint cục bộ chứa fingerprint
và số lần xuất hiện, không chia sẻ. Kết quả đã kiểm chỉ công bố số gộp.

## Kết quả kiểm toàn bộ 40.263.811 dòng

| File | Khoảng thu theo UTC | Normal | Denial of Service | Port Scanning |
|---|---|---:|---:|---:|
| part 1 | 25/03/2021 | 1.073.852 | 0 | 2.496.814 |
| part 2 | 11–12/04/2021 | 5.496.206 | 3.141.001 | 0 |
| part 3 | 28/05/2021 | 1.315.037 | 0 | 15.655 |
| part 4 | 31/05/2021 | 26.026.075 | 0 | 699.171 |

Đủ bốn file cùng 50 cột; không có giá trị trống/không hữu hạn ở tập **12
trường top** đã kiểm, không suy ra các cột còn lại sạch. `FLOW_START_SEC`
hợp lệ trên mọi dòng. `FLOW_ID` trùng `TOTAL_FLOWS_EXP` và
`FLOW_START_SEC` trùng `FIRST_SWITCHED` trên toàn bộ archive. Các cột này,
IP/port, ID phiên, timestamp và tên file không dùng làm đầu vào mô hình.
Vì DoS chỉ có ở part 2, còn nhãn chi tiết của Port Scanning thay đổi theo
file, file/thời gian và nhãn không độc lập. Bỏ các trường nhận dạng
không đảm bảo đã bỏ mọi tín hiệu đặc thù phiên.

### Cùng vector xuất hiện ở nhiều phần

Split cố định để chạy tiếp: **part 1–2 train → part 3 validation → part 4
test**. Hai tập đánh giá đều có Normal/Attack, không trùng ngày, nhưng
Attack ở cả hai chỉ là Port Scanning. Chưa đo khả năng chuyển ngày của DoS.

| Split/nhóm | Dòng thô | Dòng có vector đã thấy ở split trước | Vector phân biệt theo nhãn, chưa thấy |
|---|---:|---:|---:|
| Validation Normal | 1.315.037 | 1.038.080 (78,94%) | 172.786 |
| Validation Attack | 15.655 | 15.497 (98,99%) | 75 |
| Test Normal | 26.026.075 | 25.176.915 (96,74%) | 173.450 |
| Test Attack | 699.171 | 699.069 (99,985%) | 39 |

Khi xét overlap, không dùng nhãn trong fingerprint: vector nhìn giống hệt
vẫn tính là đã thấy dù nhãn khác. Các con số là theo phép đối chiếu hash,
không chứng minh cùng flow, IP hay phiên. 699.171 dòng attack test chỉ có
**65** vector phân biệt theo nhãn trước lọc. Vì vậy không dùng chỉ số tổng
theo từng dòng để lập luận 699.171 lần kiểm độc lập.

### Giao thức đã chốt cho baseline tiếp theo

1. Giữ nguyên bốn part, chỉ dùng top feature. Bỏ trùng trong từng split
   theo vector và nhãn; báo riêng các vector một input nhưng nhiều nhãn.
   Giữ nguyên train; loại khỏi validation mọi vector đã thấy trong train.
   Loại khỏi test mọi vector đã thấy trong train hoặc validation, bất kể
   nhãn. Nếu thêm bước loại nhãn mâu thuẫn, báo lượng mất và giữ cả phân
   tích độ nhạy, không sửa dựa trên kết quả test.
2. Fit scaler/encoder chỉ trên train sau chuẩn bị, không oversample Stage 1.
   Chọn ngưỡng LightGBM ở FPR validation ≤1%; đóng băng trước test. Báo cả
   TP/FP/TN/FN, FPR/FNR trên split theo phần và trên tập vector chưa thấy
   theo giao thức, với mẫu số rõ ràng. Không chọn model theo part 4.
3. Đây là baseline public giữ riêng **ngày và file** cho Port Scanning;
   chưa xác minh được các nhóm phiên độc lập. Chỉ 39 vector
   attack mới trước xử lý mâu thuẫn, không đủ để suy rộng hay ước lượng
   thật chắc; cần thêm capture DoS và test độc lập để kiểm tổng quát.
   Baseline này không thay thế thực nghiệm chính trên source sensor gốc
   nếu bàn giao yêu cầu nguồn đó.

[JSON kiểm chứng](results/simargl-public-archive.json) · **105 test đạt**.
Chưa huấn luyện hoặc báo số mô hình từ split này ở mốc audit.
