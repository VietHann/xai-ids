# E5: phát hiện và giải thích từng cảnh báo (prototype offline)

Luồng: **CSV đặc trưng đã biến đổi → LightGBM + gate → TabNet chỉ trên alert
→ JSON từng cảnh báo + HTML mẫu**. Chạy CPU Linux. Đây không phải Core:
không nhận PCAP hay CSV thô, chưa lưu bộ transform đã fit cho inference
mới, chưa chứng minh độ trung thực/ổn định E6 hoặc độ trễ production.

- Stage 1: [TreeSHAP](https://shap.readthedocs.io/en/stable/generated/shap.TreeExplainer.html)
  giải thích **raw margin** nhị phân, không phải trực tiếp xác suất. Kiểm
  base + tổng attribution = raw margin trên từng dòng; phần ngoài top-k
  ghi riêng để tái dựng được. Điểm gate, ngưỡng và giải thích dùng cùng ID.
- Stage 2: TabNet masks là trọng số chọn đặc trưng **không có dấu**,
  không phải đóng góp nhân quả. [LIME](https://lime-ml.readthedocs.io/en/latest/lime.html)
  luôn nhắm đúng lớp đã dự đoán, lấy background từ train thật không
  oversampling; có R² của mô hình xấp xỉ cục bộ.
- Cờ review tùy chọn dùng cutoff đã chọn trên validation, không hủy alert.
  Không stage 2 nếu không có alert. JSON dành cho tất cả alert, HTML hiển
  thị mẫu có escape; nếu đặt giới hạn giải thích thì vẫn ghi toàn bộ
  quyết định và đánh dấu bản ghi chưa được giải thích.
- Kiểm schema, thứ tự feature và ID trùng; đối chiếu hash split.
  Chỉ nạp checkpoint/pickle tin cậy do pipeline tạo. Không đăng dòng dữ
  liệu, trọng số hoặc JSON có alert thực tế lên repo.

## Bằng chứng chạy
NSL-KDD seed 42, lấy 16 dòng để kiểm luồng (8 qua gate, 8 không qua), không
dùng tập này để báo chất lượng phát hiện. Cả 8 alert có đủ TreeSHAP,
masks và LIME cho cùng ID; lần riêng 3 dòng không alert bỏ qua Stage 2.
Sai số tái dựng raw margin lớn nhất **2,49 × 10⁻¹⁴**. LIME R² median
**0,102**, khoảng **0,033–0,344** (500 perturbations): hiệu lực surrogate
thấp trên mẫu nhỏ này. Không dùng LIME một mình để kết luận nguyên nhân;
perturbation trên feature đã biến đổi có thể không tạo mẫu hợp lệ.

Ví dụ thời gian một lần trên CPU (không gồm load model/IO): Stage 1
~3,8 ms cho 16 dòng, Stage 2 ~18,0 ms cho 8 alert, TreeSHAP ~65,9 ms,
masks ~4,1 ms, LIME ~297 ms. Chỉ là số chạy thăm dò, không phải SLA.
**79 test tự động đạt tại thời điểm prototype này.** Sau các bổ sung E5/E6,
full suite sau census report đạt 252 passed ([receipt](results/test-suite-20261215-kernelshap.md));
sau bổ sung runner Stage 1 LIME đạt **265 passed, 5 warnings**
([receipt](results/test-suite-20261216-e5-stage1-lime-resume.md)). Đây là kiểm code. Census E5 Stage 1 LIME full-alert đã chạy sau đó trên năm seed cho NSL-KDD, CICIDS-2017 và SIMARGL2021 public-LABEL; xem [bảng kết quả và giới hạn](e5-stage1-lime-full-census.md).
KernelSHAP TabNet sau đó đã được mở rộng thành full census 5 seed trên
NSL/CICIDS ([báo cáo](e5-kernelshap-census.md)). Bước E6 vẫn cần đánh giá
faithfulness bằng perturbation giữ cấu trúc flow và review SOC độc lập trước
khi tuyên bố chất lượng giải thích.

## Chạy từ repo
Dùng môi trường CPU đã có LightGBM, TabNet và Torch; dùng SHAP 0.46.0,
LIME 0.2.0.1. Lấy đầu vào chỉ gồm các feature đúng thứ tự `meta.json`;
tuỳ chọn một cột định danh riêng.

```sh
python Framework/e5_explain_alerts.py --input-csv FEATURES.csv --id-column alert_id \
  --prepared-dir PREPARED_NSL --stage1-dir NSL_STAGE1_SEED42 \
  --e2-root E2_RUNS --dataset nsl-kdd --seed 42 \
  --out-json alerts.json --out-html alerts.html
```

[Trạng thái toàn bộ dự án](project-status.md).
