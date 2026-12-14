# P0: kiểm kê bằng chứng baseline bàn giao

## Phạm vi kiểm

Đối chiếu nhánh Git bàn giao `handoff/xai-ids-1-main` tại commit
`52fd86f439347521724f0c74c802fbe034728667`, thư mục local do người dùng
cung cấp `X-IDS/`, năm tài liệu được sao chép nguyên trạng ở
[`docs/handoff-original/`](handoff-original-index.md), và inventory file của
nhánh bàn giao.

## Kết quả

- Kế hoạch gốc mô tả baseline **7 mô hình single-stage đa lớp × 5 seed × 3
  nguồn**. Nó yêu cầu summary cho NSL-KDD, CICIDS và SIMARGL.
- Trong nhánh bàn giao, không tìm thấy thư mục kết quả/CSV/JSON/manifest
  khớp các run đó. Notebook `RF_LIME_SHAP.ipynb` có output nhúng cho một
  lần xử lý CICIDS và ví dụ Random Forest/LIME: số đếm lớp trước/sau bỏ
  trùng, một dòng thời gian train khoảng 0,885 phút và một dự đoán mẫu.
  Notebook không có kết quả per-seed, confusion matrix/metric tổng hợp,
  split receipt, threshold provenance hay đủ ba nguồn; đây không phải
  artifact P0 có thể tái lập.
- Output của cell đếm nhãn còn mâu thuẫn với code hiện tại trong notebook:
  code nạp và gộp 8 CSV CICIDS, trong khi output có biến đếm `BENIGN`,
  `Dos/Ddos`, v.v. nhưng đồng thời truy vấn các nhãn SIMARGL (`None`,
  `Denial of Service`, `Port Scanning`) ra `[0, 0, 0]`. Không thể xác định
  output đó thuộc đúng lần chạy/code cell hiện tại.
- Notebook chuẩn hóa mỗi cột bằng maximum của toàn bảng trước khi tách
  train/test, bỏ duplicate trên toàn bảng trước split, rồi gọi
  `train_test_split` không có `random_state`. Đây là leakage thống kê và
  không tái lập split. Cell chỉ dự đoán một hàng minh họa; không tính metric
  test aggregate. Không dùng các output này làm kết quả P0.
- E1 hiện có **105 lượt**, nhưng là phân loại nhị phân Normal/Attack. Không
  dùng E1 để lấp kết quả baseline đa lớp.
- E3 có đối chứng một tầng **LightGBM và TabNet** trên NSL/CICIDS qua seed
  42–46, với split, threshold validation, confusion và fingerprint trong
  [`e3-matched-results.md`](e3-matched-results.md) và
  [`results/e3-matched/audit.json`](results/e3-matched/audit.json). Đây là
  bằng chứng so sánh end-to-end hợp lệ cho hai baseline trên hai bộ; nó
  không khôi phục ma trận P0 7×5×3 hoặc SIMARGL.

## Trạng thái

Kết quả P0 lịch sử **chưa được xác minh**; giữ số liệu bàn giao như claim
lịch sử, không đưa vào phân tích định lượng mới. Sau đó, ma trận baseline đa
lớp mới đã chạy đủ 7 mô hình × 5 seed × 3 nguồn = 105 runs theo
`p0-multiclass-current-prepared-v2`. Receipt, input/code hash, metrics, model
và test prediction đã được kiểm đủ 105/105. Xem [báo cáo rerun hiện tại](p0-current-rerun.md)
và CSV/provenance trong `results/p0-current-v2/`.

Rerun này khép khoảng trống **baseline hiện tại** trong phạm vi prepared
random splits, nhưng không phục hồi P0 lịch sử, không xác nhận split độc lập
theo capture và không thay E1 nhị phân hay E2/E3. SIMARGL dùng archive public
2021 v1 `LABEL` theo quyết định của người dùng; SIMARGL2022 `ALERT` tiếp tục
được báo riêng. Không gộp các nguồn hoặc chuyển kết quả mới thành số lịch sử.
