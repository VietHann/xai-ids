# NSL-KDD: LIME tầng 1, tùy chọn offline

Bổ sung một phần phạm vi P5 trong kế hoạch hai tầng. Giữ nguyên
LightGBM, ngưỡng, quyết định gate, TreeSHAP và mọi giải thích tầng 2.
LIME tầng 1 là **opt-in**, chỉ cho NSL-KDD. Nó giải thích xác suất
`P(Attack)` (cột 1), không giải thích trực tiếp kết quả vượt ngưỡng
hoặc raw margin. Giá trị gốc mà LIME nhận phải khớp điểm Stage 1 đã lưu
cho đúng cảnh báo; nếu lệch thì dừng.

```sh
python Framework/nsl_core.py detect-and-explain --bundle ./nsl-bundle \
  --input-csv raw-features.csv --stage1-lime --max-explained 2 \
  --out-json ./demo/alerts.json --out-html ./demo/alerts.html
```

Dùng [bundle tin cậy](core-nsl-reproduce.md). JSON/HTML thêm một mục
riêng cho LIME tầng 1, không thay cho LIME tầng 2. Không khởi tạo module
giải thích ở đường đi không có alert. Thử thực tế trên cùng CSV demo:
2/4 dòng qua gate, cả 2 nhận thêm LIME và toàn bộ quyết định cũng như
nội dung giải thích cũ khớp; CSV 2 dòng không cảnh báo vẫn skip Stage 2
và LIME tầng 1. **116 test đạt.**

## Pilot chất lượng

Dùng KDDTest+ seed mô hình 42, ngưỡng như baseline; chọn có chủ đích
**12 alert** gồm 4 báo giả và 2 phát hiện đúng mỗi nhóm attack. Background
512 dòng từ train thật, không resample. LIME 500 perturbations,
seeds 42/43/44, top-5. Protocol/service/flag được gộp thành biến phân
loại rồi khôi phục one-hot, kể cả mã unknown toàn 0; không tạo bộ
one-hot mâu thuẫn. Khoảng giá trị và phụ thuộc của các trường số vẫn
có thể không hợp lệ cho flow thật.

| Kiểm tra | Kết quả |
|---|---:|
| LIME R² trung vị, 36 lần fit | 0,264 |
| Jaccard top-5 giữa các seed LIME, trung bình | 0,405 |
| Jaccard top-5 giữa LIME và TreeSHAP gộp nhóm, trung bình | 0,278 |
| Thời gian LIME p50 / p95 trên CPU, không gồm load | 172 / 196 ms |
| Sai số tái dựng TreeSHAP raw margin lớn nhất | 1,55 × 10⁻¹⁴ |

Có cảnh báo số học ở một số lần fit surrogate. Mức khớp thấp và danh sách
đặc trưng thay đổi theo seed; giữ LIME ở chế độ tùy chọn, không dùng để
thay TreeSHAP hay đổi quyết định IDS. LIME dùng xác suất, TreeSHAP dùng
raw margin; mức trùng danh sách không phải phép so hai trị attribution
cùng thang hoặc chứng minh nguyên nhân.

[Số liệu tổng hợp](results/nsl-stage1-lime.json). Audit lại bằng:

```sh
python Framework/stage1_lime.py --prepared-dir ./nsl-bundle/prepared \
  --stage1-dir ./nsl-bundle/experiment/nsl-kdd/stage1/seed42 \
  --out /tmp/nsl-stage1-lime-audit.json
```
