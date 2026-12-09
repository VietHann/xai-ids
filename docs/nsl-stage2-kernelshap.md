# NSL-KDD: KernelSHAP tầng 2, kiểm offline

Bổ sung pilot SHAP tầng 2 theo kế hoạch kỹ thuật. Không chạy trong luồng
`detect-and-explain`, không đổi model, gate hay cờ xem lại. Dùng bundle
NSL tin cậy và kiểm hash, thứ tự đặc trưng, bảng nhãn và điểm gate trước
khi chấm. Với mỗi alert, cố định **lớp mà TabNet dự đoán** rồi giải thích
xác suất có điều kiện của đúng lớp đó bằng identity link; không phải điểm
LightGBM hay xác suất end-to-end.

[KernelExplainer](https://shap.readthedocs.io/en/stable/generated/shap.KernelExplainer.html)
dùng nền 12 dòng lấy có seed từ train thật (không dùng SMOTE). Nén
protocol/service/flag thành biến nhóm rồi mở lại nguyên one-hot để không
tạo trạng thái one-hot mâu thuẫn. Việc trộn các nhóm vẫn có thể phá quan
hệ giữa đặc trưng; đây không phải lưu lượng hợp lệ hay bằng chứng nhân
quả. Thử hai mức yêu cầu 128/256 liên minh, cấu hình
`l1_reg="num_features(12)"`, so hai seed 42 và 43 ở mức 256.
So top-5 theo độ lớn với TabNet Masks đã gộp nhóm và LIME nhóm chạy
trên nền 512 dòng train thật. Không so trị attribution trực tiếp giữa
các phương pháp.

## Kiểm chứng đã chạy

**8 alert KDDTest+ thực tế sau gate**: 4 báo giả Normal và 1 phát hiện
đúng nhị phân từ mỗi nhóm DoS, Probe, R2L, U2R. Nhãn **dự đoán tầng 2**
chỉ phủ DoS (3), Probe (4) và U2R (1); không có dự đoán R2L trong mẫu.
Mẫu chọn có chủ đích, không đại diện cho toàn bộ cảnh báo.

| Kiểm tra | Kết quả |
|---|---:|
| Sai số cộng lớn nhất khi khôi phục xác suất lớp đã chọn | 4,77 × 10⁻⁷ |
| Jaccard top-5 giữa mức 128 và 256 (mean) | 0,619 |
| Jaccard top-5 giữa hai seed tại mức 256 (mean) | 0,631 |
| Jaccard top-5 với TabNet Masks (mean) | 0,360 |
| Jaccard top-5 với LIME nhóm (mean) | 0,320 |
| Thời gian KernelSHAP p50/p95 mức 128, CPU | 43/58 ms |
| Thời gian KernelSHAP p50/p95 mức 256, CPU | 73/90 ms |

Thời gian chỉ đo lời gọi giải thích sau khi đã nạp mô hình/nền, không là
SLA. Sai số cộng nhỏ không đảm bảo xếp hạng ổn định; các budget/seed
cho overlap khác nhau. Một nền nhỏ và một model seed chưa đủ để chốt
E6 hay kết luận theo từng lớp. Chưa có báo cáo SHAP toàn cục theo lớp
hoặc chứng minh cho CICIDS. **119 test đạt.**

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  python Framework/stage2_kernelshap_audit.py --bundle ./nsl-bundle \
    --out /tmp/nsl-stage2-kernelshap.json
```

[JSON tổng hợp](results/nsl-stage2-kernelshap.json). Không công bố cảnh
báo từng dòng, vector nền hay checkpoint.
