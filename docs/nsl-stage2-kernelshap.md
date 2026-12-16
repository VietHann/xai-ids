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

## Mẫu phân tầng cố định qua năm seed trên GPU

Ngày 14/12/2026, chạy trên Colab Tesla T4 với cùng 104 alert KDDTest+ cho
cả model seed **42–46**: tối đa 25 hàng được gate cho từng nhãn thật và 4
Normal false positive. Cả năm gate chấp nhận đúng cùng các hàng. Mỗi model
giải thích xác suất TabNet có điều kiện cho lớp attack dự đoán, với KernelSHAP
41 nhóm feature, 12 dòng background train, budget 128/256 và hai seed ở 256;
LIME đối chứng dùng 512 dòng train và 500 perturbation. Aggregate verifier
kiểm hash cố định của hàng test, background KernelSHAP và background LIME.

| Nhãn dự đoán | Support theo model seed 42, 43, 44, 45, 46 | Mean top-5 Jaccard giữa 10 cặp model seed |
|---|---:|---:|
| DoS | 44, 32, 30, 31, 31 | 0,226 |
| Probe | 20, 28, 29, 27, 41 | 0,343 |
| R2L | 30, 30, 30, 8, 12 | 0,240 |
| U2R | 10, 14, 15, 38, 20 | 0,276 |

Qua năm seed, sai số cộng tối đa nằm trong **4,4–6,7×10⁻¹⁶**. Jaccard
top-5 giữa budget 128/256 theo seed là **0,555–0,640**; giữa hai seed của
KernelSHAP ở budget 256 là **0,596–0,697**. Thời gian budget 256 có p50
**83,5–84,3 ms** và p95 **117,7–124,3 ms**. Xếp hạng qua model seed còn
thấp hơn, mean Jaccard **0,226–0,343** tùy lớp dự đoán. Đây là kết quả âm
về độ ổn định: top-5 thay đổi đáng kể khi đổi model seed trên cùng hàng
đánh giá. R2L/U2R có support dự đoán thấp ở một số seed, nên ranking của
hai lớp này đặc biệt chưa chắc.

Mẫu giữ cố định SHA-256
`9c43f3c7c6cbf448b43b17bdb1b1b9da320aa388efa9cc18e89b39346b73a930`;
hash của 512 dòng background LIME và 12 dòng KernelSHAP cũng được ghi trong
mỗi report. Môi trường Colab dùng Python 3.13.18, SHAP 0.50.0, NumPy 2.4.6,
scikit-learn 1.6.1 và pytorch-tabnet 4.1.0; checkpoint chứa LabelEncoder từ
scikit-learn 1.5.2 nên runtime phát `InconsistentVersionWarning`.

[Aggregate 5 seed](results/stage2-kernelshap-nsl-stratified-multiseed.json) ·
[seed 42](results/stage2-kernelshap-nsl-stratified-seed42.json) ·
[seed 43](results/stage2-kernelshap-nsl-stratified-seed43.json) ·
[seed 44](results/stage2-kernelshap-nsl-stratified-seed44.json) ·
[seed 45](results/stage2-kernelshap-nsl-stratified-seed45.json) ·
[seed 46](results/stage2-kernelshap-nsl-stratified-seed46.json).

Đây vẫn chỉ là mẫu test đã dùng trong các thực nghiệm trước, không phải
holdout mới hay census toàn bộ alert. Coalition giữ one-hot theo nhóm nhưng
không bảo toàn mọi quan hệ của flow; additivity không chứng minh giải thích
nhân quả. Đã có phép đo cùng protocol trên [CICIDS-2017](cicids-stage2-kernelshap.md),
cũng dùng mẫu phân tầng cố định qua năm seed.

Lệnh tái chạy trên Colab CLI từ repo root, với bundle `.local/runs/nsl-seed42`
đến `nsl-seed46`:

```sh
tar -czf .local/runs/colab-kernelshap-multiseed-input.tar.gz \
  Framework scripts/colab_kernelshap_run.py .local/runs/nsl-seed{42..46}
colab new -s xaiids-kernelshap-5seed --gpu T4
colab upload -s xaiids-kernelshap-5seed .local/runs/colab-kernelshap-multiseed-input.tar.gz \
  /content/xaiids-kernelshap-input.tar.gz
colab exec -s xaiids-kernelshap-5seed --timeout 0 -f scripts/colab_kernelshap_run.py
colab download -s xaiids-kernelshap-5seed \
  /content/xaiids-kernelshap/stage2-kernelshap-nsl-stratified-multiseed.json \
  docs/results/stage2-kernelshap-nsl-stratified-multiseed.json
colab stop -s xaiids-kernelshap-5seed
```

Thời gian chỉ đo lời gọi giải thích sau khi đã nạp mô hình/nền, không là
SLA. Sai số cộng nhỏ không đảm bảo xếp hạng ổn định; các budget/seed
cho overlap khác nhau. Một nền nhỏ và một model seed chưa đủ để chốt
E6 hay kết luận theo từng lớp. Bổ sung sau pilot: đã có global TreeSHAP
Stage 1 và TabNet masks theo lớp trên toàn test NSL/CICIDS seed 42
([báo cáo và hash](results/core-local-cpu.md)); ngoài ra có [KernelSHAP
Stage 2 phân tầng 104 alert NSL qua năm model seed trên T4](results/stage2-kernelshap-nsl-stratified-multiseed.json).
Đây là global ranking mô tả trên mẫu test, không phải census toàn bộ alert.
CICIDS KernelSHAP đã được thêm trong [báo cáo riêng](cicids-stage2-kernelshap.md);
phần pilot này ban đầu chưa có KernelSHAP toàn test và ghi nhận **119 test
đạt tại thời điểm chạy pilot**. Sau đó, full census 5 seed đã chạy cho cả
NSL/CICIDS; xem [báo cáo census và artifacts có hash](e5-kernelshap-census.md).
Test suite tại thời điểm census có 252 passed, 4 warnings ([receipt](results/test-suite-20261215-kernelshap.md));
suite Core SIMARGL trước runner E5 có **261 passed**; sau runner Stage 1 LIME đạt **265 passed, 5 warnings**
([receipt lịch sử](results/test-suite-20261216-e5-stage1-lime-resume.md)).
Suite sau runner TRUST Lab đạt **280 passed, 4 warnings**
([receipt lịch sử](results/test-suite-20261216-trustlab-transfer.md)); suite đầy đủ mới nhất đạt
**283 passed, 4 warnings** sau PCAP testbench ([receipt](results/test-suite-20261216-packet-testbed.md)).

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  python Framework/stage2_kernelshap_audit.py --bundle ./nsl-bundle \
    --out /tmp/nsl-stage2-kernelshap.json
```

[JSON tổng hợp](results/nsl-stage2-kernelshap.json). Không công bố cảnh
báo từng dòng, vector nền hay checkpoint.
