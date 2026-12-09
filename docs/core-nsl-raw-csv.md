# Core pilot: offline CSV đặc trưng thô NSL-KDD

Prototype E5 có hai chế độ: CSV đã biến đổi như trước, hoặc CSV NSL-KDD
chưa chuẩn hoá (41 cột đặc trưng gốc, có header, không kèm `label` hay
`difficulty`). Chế độ thô đối chiếu cột theo tên, giữ nguyên thứ tự dòng,
và cho phép cột `alert_id` duy nhất khi chỉ định `--id-column alert_id`.
Nó không đọc PCAP, không trích xuất đặc trưng mạng và không theo dõi online.

## Chạy với artifact thực nghiệm sẵn có

Từ thư mục gốc repo, dùng các thư mục artifact tin cậy do pipeline tạo.
Chuẩn bị dữ liệu với `NSL_preprossing.py --oversample none`. E2, E3 và
bản demo phải trỏ về cùng bộ dữ liệu chuẩn bị; checkpoint E3 Stage 1 phải
khớp ngưỡng và manifest tương ứng. Xem [E2](e2-matched-results.md),
[E3](e3-matched-fpr.md) và [E5](e5-alert-explanations.md).

```sh
python Framework/nsl_csv_transform.py \
  --train-file /path/to/KDDTrain+.txt \
  --prepared-dir /path/to/prepared \
  --out nsl-transform.json

python Framework/e5_explain_alerts.py \
  --input-csv /path/to/raw-features.csv \
  --nsl-transform-spec nsl-transform.json \
  --prepared-dir /path/to/prepared \
  --stage1-dir /path/to/stage1/seed42 \
  --e2-root /path/to/e2-runs \
  --dataset nsl-kdd --seed 42 \
  --out-json alerts.json --out-html alerts.html
```

Exporter chỉ dùng file train gốc, tái tạo phần fit từ seed/tỉ lệ validation
trong metadata; không đọc file test, không fit trên validation. Nó xác nhận
ma trận và nhãn train khớp tuyệt đối trước khi ghi JSON thuần: tham số scaler,
vocabulary one-hot, schema và SHA-256 của metadata và artifact train. Lúc
inference transform được đối chiếu với manifest E2 đã kiểm và metadata;
hash của transform xuất hiện trong JSON báo cáo. Đây là kiểm tra tính nhất
quán của **artifact nội bộ tin cậy**, không phải chữ ký xác thực tệp ngoài.
Không tải model/pickle từ nguồn không tin cậy.

Danh mục lạ hợp lệ giữ nguyên hành vi `handle_unknown=ignore`: nhóm one-hot
tương ứng toàn 0, với bộ đếm riêng từng cột trong JSON. Chuỗi trống, số không
hữu hạn, cột thiếu/thừa/trùng và dòng sai số lượng trường bị từ chối. Tùy
chọn ID không trở thành đặc trưng. Không có cảnh báo thì không tải TabNet,
không chạy XAI.

## Kiểm chứng CPU, seed 42

- Từ toàn bộ **22.544 dòng KDDTest+**, bỏ hai cột nhãn và difficulty rồi
  đọc lại bằng chế độ CSV thô: ma trận **22.544 × 122** khớp chính xác với
  `X_test.pkl`. Toàn bộ xác suất Stage 1 bằng hệt mảng đã lưu trong E3
  (sai số tuyệt đối lớn nhất **0**); không có danh mục lạ trong test chính
  thức. Trường hợp danh mục lạ được kiểm riêng với sklearn.
- Smoke test có chủ đích, **8 dòng**: **4** không cảnh báo, **4** cảnh báo
  được giải thích bằng TreeSHAP, TabNet Masks và LIME, kiểm cả JSON lẫn HTML.
  Smoke test riêng **3 dòng** không cảnh báo xác nhận Stage 2 không được tải.
  Đây không phải mẫu ngẫu nhiên để báo tỷ lệ cảnh báo hay chất lượng XAI.
- **94 tests pass** trong môi trường kiểm chứng.

Phần này nghiệm thu được đường đi **CSV → transform → phát hiện → giải thích
trên NSL-KDD đã chuẩn bị**. Nó chưa cấp một bundle train/inference độc lập,
chưa hỗ trợ CSV thô CICIDS/SIMARGL, và không cải thiện FPR NSL test đã báo
trong E3. Stage 2 và LIME vẫn dùng checkpoint và train background tin cậy;
giới hạn fidelity của E6 còn nguyên.
