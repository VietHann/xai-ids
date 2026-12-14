# CICIDS-2017: KernelSHAP tầng 2 trên mẫu phân tầng

## Phạm vi

Audit offline TabNet Stage 2, không train lại, dùng Core bundle seed 42–46
đã xác minh. Năm bundle có cùng split/test rows và schema 15 đặc trưng số
CICIDS; mỗi đặc trưng được giữ thành một nhóm singleton. Mẫu gồm 140 alert
cố định: 4 BENIGN, tối đa 25 theo từng lớp attack và 11 Infiltration (toàn
bộ lớp hiếm được cả năm gate định tuyến). Mẫu được chọn từ phần giao các
alert qua cả năm gate; hash chỉ số hàng test chung là
`7e9e5148c718467a582d913a2c1331703de5a38c3c2d62ce8523fdd929fd3269`.

Mỗi model seed dùng cùng 512 hàng train thật làm nền LIME, trong đó 12 hàng
đầu làm nền KernelSHAP. SHAP giải thích xác suất TabNet có điều kiện cho lớp
attack được dự đoán, identity link, 128/256 masks và hai seed thuật toán ở
budget 256; so sánh với LIME và TabNet masks. Chạy trên Google Colab Tesla
T4, Python 3.13.18, Torch 2.14.1+cu130, SHAP 0.50.0,
scikit-learn 1.6.1, pytorch-tabnet 4.1.0.

## Kết quả

- Cả năm seed hoàn tất trên cùng 140 hàng; hash test sample, background,
  split, bundle, checkpoint và source đã được xác minh cục bộ.
- Sai số cộng lớn nhất: `4.44e-16`.
- Mean top-5 Jaccard giữa các model seed theo lớp dự đoán: DoS/DDoS 0,353;
  PortScan 0,652; Brute Force 0,464; Web Attack 0,377; Bot 0,476;
  Infiltration 0,488.
- Trong cùng một model, top-5 overlap giữa budget 128/256 là 0,613–0,774;
  giữa hai seed KernelSHAP ở budget 256 là 0,696–0,834. Vì vậy độ ổn định
  liên model thay đổi theo lớp và nhìn chung thấp hơn độ lặp thuật toán.
- p50/p95 latency KernelSHAP ở budget 256 xấp xỉ 74/110–114 ms mỗi alert;
  chỉ tính lời gọi explainer sau khi model/background đã nạp, không phải SLA.

Lớp Infiltration có 11 hàng thật nhưng support dự đoán theo model chỉ 12–17;
PortScan có support 12–28. Các ranking đó nhạy với số mẫu. Đây là mô tả
trên test split đã dùng trước đó, không phải holdout mới hay census toàn
cảnh báo. Additivity chỉ là kiểm tra số học. KernelSHAP coalition độc lập
không giữ mọi quan hệ flow; kết quả không chứng minh fidelity, tính nhân quả
hay ích lợi SOC. Artifact per-seed chứa hash, support, runtime, ranking và
chỉ số; không công bố vector theo dòng.

## Artifact

- [Aggregate 5 seed](results/stage2-kernelshap-cicids-2017-stratified-multiseed.json)
- [Seed 42](results/stage2-kernelshap-cicids-2017-stratified-seed42.json) ·
  [43](results/stage2-kernelshap-cicids-2017-stratified-seed43.json) ·
  [44](results/stage2-kernelshap-cicids-2017-stratified-seed44.json) ·
  [45](results/stage2-kernelshap-cicids-2017-stratified-seed45.json) ·
  [46](results/stage2-kernelshap-cicids-2017-stratified-seed46.json)

Tái lập từ repo root sau khi có năm bundle đã xác minh ở
`.local/runs/cic-seed42`…`cic-seed46`:

```sh
python scripts/package_colab_kernelshap.py --dataset cicids-2017 \
  --out .local/runs/colab-kernelshap-cicids-input.tar.gz
colab new -s xaiids-kernelshap-cicids5seed --gpu T4
colab upload -s xaiids-kernelshap-cicids5seed \
  .local/runs/colab-kernelshap-cicids-input.tar.gz /content/xaiids-kernelshap-input.tar.gz
colab exec -s xaiids-kernelshap-cicids5seed --timeout 0 \
  --env XAI_KERNELSHAP_DATASET=cicids-2017 -f scripts/colab_kernelshap_run.py
colab download -s xaiids-kernelshap-cicids5seed \
  /content/xaiids-kernelshap/stage2-kernelshap-cicids-2017-stratified-multiseed.json \
  docs/results/stage2-kernelshap-cicids-2017-stratified-multiseed.json
colab stop -s xaiids-kernelshap-cicids5seed
```

Runner dùng `scripts/colab_kernelshap_run.py` và khóa mẫu trên giao các
gate của năm seed. Runtime Colab đã được dừng sau khi tải artifact. Năm lần
unpickle log `InconsistentVersionWarning` cho LabelEncoder
được tạo bởi scikit-learn 1.5.2 trong runtime 1.6.1; cần giữ lại cảnh báo
tương thích này khi diễn giải, dù mọi hash, xác suất gate và phép tái lập
artifact đều qua kiểm tra.
