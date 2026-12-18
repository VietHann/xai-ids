# E6 Stage 1 trên SIMARGL2021 public-LABEL

> **Kết quả lịch sử trên split E1 đã thay thế.** Phép đo dưới đây dùng split
> SIMARGL E1 cũ có archive-wide label curation. Không xem đây là E6 trên split
> grouped-vector hiện hành; kết quả mới đã hoàn tất ở
> [báo cáo grouped-vector Stage 1](e6-simargl-grouped-vector-stage1.md) với
> receipt và refit ràng buộc theo E1 manifest.

Lượt lịch sử này dùng split SIMARGL2021 public v1 `LABEL` trước grouped-vector,
không phải split E1 chính hiện hành. Không thay nguồn bằng SIMARGL2022 `ALERT`,
không dùng strict temporal split, không tạo Stage 2. Năm seed được chạy sau khi
kiểm tra parity với E1 của split cũ. Kết quả đo fidelity LIME trên neighbor
validation thật, không phải đánh giá detection mới hoặc capture độc lập. Xem
[báo cáo grouped-vector hiện hành](e6-simargl-grouped-vector-stage1.md) cho kết
quả đúng manifest E1 chính.

## Dữ liệu và gate

Runner chỉ chấp nhận prepared split ở
`.local/runs/simargl2021-public-e1-prepared/` khi SHA-256 của `meta.json` và
sáu file `X/Y_{train,val,test}.pkl` trùng E1 manifest. Manifest phải đúng
source/schema `public-LABEL`, split seed 42, stratified unique-vector
60/10/30, support 758.546/126.425/379.274, không oversample; mã E1
(`e1_stage1_bench.py`, `All_models.py`, `threshold_audit.py`) cũng phải còn
đúng hash ghi trong manifest.

E1 không lưu checkpoint hay vector xác suất để tái nạp, nên runner dựng lại
LightGBM seed 42–46 bằng đúng hàm và cấu hình E1. Việc dựng lại chạy trong
process LightGBM riêng, trước khi process giải thích import Torch. Mỗi seed
chỉ được nhận khi khớp E1 receipt: best iteration, ngưỡng/rule, validation và
test FPR/FNR/F1/ROC-AUC/AP, cùng support/FN/FNR/recall của DoS và Port
Scanning. So số thực dùng `rtol=1e-9`, `atol=1e-12`; không khớp thì dừng,
không xuất E6 receipt. Checkpoint, xác suất val/test và parity receipt được
ghi ở thư mục `--stage1-rebuild-dir` riêng, kèm hash source/dữ liệu/E1.
Khi resume, runner tái sử dụng seed chỉ nếu manifest và toàn bộ receipt/hash
khớp; seed dở hoặc sai được chuyển vào `.recovery` trước khi refit lại.

Gate seed 42 và ngưỡng đã chọn trên validation cố định việc lấy mẫu: tối đa
30 routed alert theo từng nhãn thật (Normal false alert, DoS, Port Scanning),
seed lấy mẫu 101. Dự kiến có 90 anchor theo support seed 42; receipt phải
ghi support thực tế.

## Phép đo

- Với mỗi anchor, lấy 24 vector validation thật gần nhất trong pool đã qua
  gate seed 42; pool được khử trùng, giới hạn 8.192 hàng và loại vector bằng
  anchor. Khoảng cách số học dùng IQR của mẫu nền 512 dòng từ train; nhóm
  categorical dùng khớp/không khớp.
- Lấy 512 dòng nền từ train nguyên bản, không oversample. `PROTOCOL_MAP` là
  một categorical feature: bốn cột one-hot được gộp thành một nhóm, LIME và
  TreeSHAP đều xếp hạng theo 12 feature semantic thay vì 15 cột mã hóa.
- Dùng LIME seeds 42–44, 500 perturbations, top-5. So fidelity trên 24
  neighbor thật, LIME top-k với TreeSHAP raw-margin top-k, additivity,
  stability theo seed, support theo lớp và thời gian. Báo per-seed và tổng
  hợp mean ± sample SD; không gọi điểm LIME là nguyên nhân.

## Lệnh chạy và receipt

Lệnh sau dùng Docker CPU local; `/workspace/.local/runs` là input đã pin,
`/work` là thư mục output riêng. Chọn output mới, không ghi đè lượt cũ.

```sh
scripts/local.sh run python Framework/e6_stage1_real_neighbors.py \
  --dataset simargl2021-public-LABEL \
  --prepared-dir /workspace/.local/runs/simargl2021-public-e1-prepared \
  --e1-results /workspace/.local/runs/e1-simargl2021-public-v1 \
  --stage1-rebuild-dir /work/e6-simargl-stage1-refit-20261214 \
  --out /work/e6-stage1-real-neighbors-simargl-public-20261214.json
```

Mỗi seed refit khớp best iteration, ngưỡng/rule validation, FPR/FNR/F1/ROC-AUC/AP
trên validation và test, cùng support/FN/FNR/recall theo DoS và Port Scanning.
Receipt aggregate được lưu tại
[`docs/results/e6-stage1-real-neighbors-simargl-public.json`](results/e6-stage1-real-neighbors-simargl-public.json).
Report verifier đã nhận receipt SIMARGL cùng receipt NSL/CICIDS và xuất 16 CSV,
9 PNG; các file đó ở `.local/runs/e6-all-datasets-20261214/`.

## Kết quả

| Chỉ số (mean ± SD qua 5 model seed) | Kết quả |
|---|---:|
| MAE LIME trên neighbor thật | **0,4494 ± 0,1007** |
| MAE đối chứng xác suất tại anchor | **0,0972 ± 0,0060** |
| Lợi thế đối chứng − LIME | **−0,3521 ± 0,1023** |
| R² fit perturbation nội bộ LIME | 0,1911 ± 0,0491 |
| Top-5 Jaccard LIME / TreeSHAP | 0,3664 ± 0,0147 |
| Top-5 Jaccard giữa 3 seed LIME | 0,4306 ± 0,0272 |
| LIME latency | 106,6 ± 2,3 ms/anchor |
| TreeSHAP latency | 2,42 ± 0,34 ms/anchor |
| Tối đa sai số cộng TreeSHAP | 5,42 × 10⁻¹⁴ |

| Lớp thật (30 anchor/lớp) | MAE LIME | MAE baseline | Lợi thế baseline − LIME |
|---|---:|---:|---:|
| Normal (false alerts) | 0,1636 ± 0,0058 | 0,1304 ± 0,0071 | −0,0332 ± 0,0093 |
| Denial of Service | 0,6512 ± 0,1639 | 0,000015 ± 0,000010 | −0,6512 ± 0,1639 |
| Port Scanning | 0,5333 ± 0,1325 | 0,1613 ± 0,0137 | −0,3720 ± 0,1366 |

Độ lệch chuẩn trong cả hai bảng là sample SD giữa năm model seed, không phải
khoảng tin cậy. Sai số lớn tập trung ở neighbor của DoS và Port Scanning; LIME
đôi khi xấp xỉ được chính phân bố perturbation nhưng không tái tạo được điểm
model trên các neighbor thật.

Lợi thế âm ở cả năm model seed (từng seed từ −0,2595 đến −0,4651): với protocol
này, LIME xấp xỉ xác suất trên 24 neighbor thật kém đối chứng hằng tại anchor.
R² nội bộ chỉ đo fit trên perturbation tổng hợp và không mâu thuẫn với fidelity
thấp trên neighbor thật. Kết quả cho thấy LIME không đủ tin cậy làm giá trị xác
suất thay thế.

## Giới hạn và diễn giải

```sh
scripts/local.sh run python Framework/report_research.py \
  --out /work/published-audit-e6-simargl \
  --e6-stage1-simargl /workspace/docs/results/e6-stage1-real-neighbors-simargl-public.json
```

Test split này được curation sau khi xét nhãn mâu thuẫn của toàn archive trước
khi chia. Đây là E6 mô tả trên split E1 đã sử dụng, không phải holdout độc
lập theo capture/session. Validation đã tham gia chọn model; không dùng kết
quả này để chỉnh threshold hay cấu hình. Phép đo không bao gồm Stage 2, biến
đổi cấu trúc, đánh giá SOC hoặc SLA. Dữ liệu từng dòng và model refit nằm trong
`.local/runs/`; receipt tổng hợp công bố hash và metric, không mang vector theo
từng cảnh báo.
