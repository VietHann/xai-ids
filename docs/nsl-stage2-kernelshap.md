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

## Mẫu phân tầng rộng hơn trên GPU

Ngày 14/12/2026, chạy cùng bundle NSL seed 42 trên Colab Tesla T4, lấy
ngẫu nhiên có seed tối đa 25 alert được gate cho từng nhãn thật (Normal tối
đa 4 false positive). Có **104 alert**: 4 Normal, 25 DoS, 25 Probe, 25 R2L,
25 U2R. Target vẫn là xác suất TabNet có điều kiện cho lớp attack được dự
đoán. KernelSHAP dùng nền 12 dòng train thật, 41 nhóm feature, budget
128/256 và hai seed ở budget 256; LIME đối chứng dùng 512 dòng train và
500 perturbation. Bundle, split và source có SHA-256 trong JSON.

| Đo lường | Kết quả |
|---|---:|
| Sai số cộng lớn nhất | 4,44 × 10⁻¹⁶ |
| Top-5 Jaccard giữa budget 128/256 (mean) | 0,655 |
| Top-5 Jaccard giữa seed 42/43 ở 256 (mean) | 0,735; median 0,667 |
| Top-5 Jaccard với TabNet masks / grouped LIME (mean) | 0,317 / 0,251 |
| KernelSHAP budget 256, p50/p95 | 79,3 / 119,5 ms |
| LIME R² p50 | 0,146 |
| Cảnh báo hồi quy LIME bị điều kiện kém | 72 `LinAlgWarning` |

Theo lớp **được TabNet dự đoán**, support/top-5 KernelSHAP mean-absolute:
DoS (44): `service`, `dst_host_same_src_port_rate`, `dst_host_count`,
`flag`, `dst_host_diff_srv_rate`; Probe (20): `dst_host_diff_srv_rate`,
`service`, `dst_host_srv_count`, `diff_srv_rate`,
`dst_host_same_src_port_rate`; R2L (30): `service`, `Protocol_type`,
`srv_serror_rate`, `flag`, `same_srv_rate`; U2R (10): `root_shell`,
`num_root`, `dst_host_count`, `service`, `urgent`. Các ranking là mô tả
trên mẫu test phân tầng nhỏ, không phải census toàn bộ alert. 72 cảnh báo
solver thuộc các hồi quy LIME; additivity KernelSHAP vẫn đạt sai số nêu
trên, nhưng cảnh báo làm giảm độ tin cậy của so sánh LIME.

Runtime Colab dùng Python 3.13.18, SHAP 0.50.0, NumPy 2.4.6,
scikit-learn 1.6.1 và pytorch-tabnet 4.1.0; bundle được tạo với
scikit-learn 1.5.2 nên phát `InconsistentVersionWarning` khi đọc
`LabelEncoder`. Kết quả giữ nguyên checksum artifact và kiểm parity gate,
nhưng môi trường lệch phiên bản là giới hạn tái lập cần lưu ý. Đây vẫn là
phép đo một model seed và một background; không thay lời kết E6, không xác
nhận tính nhân quả hay tính hợp lệ của flow được tạo bởi coalition.

[JSON kết quả phân tầng và hash](results/stage2-kernelshap-nsl-stratified-seed42.json).

Lệnh tái chạy trên Colab CLI từ repo root, với bundle local tại
`.local/runs/nsl-seed42`:

```sh
tar -czf .local/runs/colab-kernelshap-input.tar.gz \
  Framework scripts/colab_kernelshap_run.py .local/runs/nsl-seed42
colab new -s xaiids-kernelshap --gpu T4
colab upload -s xaiids-kernelshap .local/runs/colab-kernelshap-input.tar.gz \
  /content/xaiids-kernelshap-input.tar.gz
colab exec -s xaiids-kernelshap --timeout 0 -f scripts/colab_kernelshap_run.py
colab download -s xaiids-kernelshap \
  /content/xaiids-kernelshap/stage2-kernelshap-nsl-stratified-seed42.json \
  docs/results/stage2-kernelshap-nsl-stratified-seed42.json
colab stop -s xaiids-kernelshap
```

Thời gian chỉ đo lời gọi giải thích sau khi đã nạp mô hình/nền, không là
SLA. Sai số cộng nhỏ không đảm bảo xếp hạng ổn định; các budget/seed
cho overlap khác nhau. Một nền nhỏ và một model seed chưa đủ để chốt
E6 hay kết luận theo từng lớp. Bổ sung sau pilot: đã có global TreeSHAP
Stage 1 và TabNet masks theo lớp trên toàn test NSL/CICIDS seed 42
([báo cáo và hash](results/core-local-cpu.md)); ngoài ra có [KernelSHAP
Stage 2 phân tầng 104 alert NSL seed 42 trên T4](results/stage2-kernelshap-nsl-stratified-seed42.json).
Đây chỉ là global ranking mô tả cho mẫu test stratified, không phải census
toàn bộ alert hay nhiều seed. CICIDS KernelSHAP và KernelSHAP toàn test vẫn
chưa có. **119 test đạt ở thời điểm pilot.**

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  python Framework/stage2_kernelshap_audit.py --bundle ./nsl-bundle \
    --out /tmp/nsl-stage2-kernelshap.json
```

[JSON tổng hợp](results/nsl-stage2-kernelshap.json). Không công bố cảnh
báo từng dòng, vector nền hay checkpoint.
