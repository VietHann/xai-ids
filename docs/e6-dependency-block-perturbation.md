# E6: donor perturbation theo cụm phụ thuộc CICIDS

**Kết quả thăm dò, không phải bằng chứng faithfulness cuối cùng.** Phép đo
này cải thiện donor test đã công bố bằng cách thay nguyên cụm đặc trưng tương
quan mạnh, sau đó chỉ phân tích các biến thể nằm trong ngưỡng hỗ trợ cục bộ
P95 của dữ liệu validation thật. Việc này giảm hybrid xa lân cận dữ liệu,
nhưng không chứng minh một vector thỏa mọi ràng buộc giao thức hoặc là một
flow thật. Nghiên cứu về feature phụ thuộc cũng cảnh báo việc thay từng cột
độc lập có thể ngoại suy ra vùng không thực tế; các phương pháp conditional
sampling dùng nhóm có điều kiện để hạn chế vấn đề đó ([conditional subgroup
approach](https://link.springer.com/article/10.1007/s10618-022-00901-9),
[conditional permutation, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/d60e14c19cd6e0fc38556ad29ac8fbc9-Abstract-Conference.html)).

## Protocol

- Dataset CICIDS-2017 dùng lại prepared split và Stage 1/Stage 2 bundle đã
  được xác minh trong E6 trước đó. Split này đã được dùng ở các kết quả
  nghiên cứu khác, không phải capture mới.
- Chọn 191 test alert thật đã qua gate: tối đa 30 mỗi nhãn thật; Infiltration
  chỉ có 11 alert. Cùng các anchor giữ nguyên qua 5 model seed (42–46) và 3
  LIME seed (42–44). Seed model 42/LIME 42 được xem trước như pilot để kiểm
  recipe, vì vậy ma trận mở rộng là thăm dò, không phải kiểm định confirmatory.
- Chỉ trên `X_train`, gom các cột numeric thành connected components khi
  |Spearman ρ| ≥ 0,98. Có 8 block: Packet Length Std/Variance; nhóm 5 cột
  Bwd bytes/segment; Destination Port; mỗi Init Window riêng; nhóm Fwd bytes;
  Average Packet Size/Packet Length Mean; Max Packet Length. Một donor lấy
  toàn bộ giá trị trong block cùng một hàng thật validation.
- Chọn 24 hàng validation qua gate gần anchor nhất; lấy 8 donor mỗi anchor.
  Ngưỡng P95 tính riêng từ khoảng cách nearest-neighbor leave-one-out trong
  24 hàng đó, bằng L1 clip theo IQR của train. Donor/top group và baseline
  random thay cùng số block. Hàng hybrid chưa bao giờ được dùng làm alert
  mẫu, train hoặc đánh giá detection.
- TreeSHAP raw-margin xếp block cho Stage 1; score change của nó dùng xác
  suất Attack. TabNet masks và LIME xếp block cho xác suất lớp Stage 2 mà
  TabNet dự đoán. Score change chỉ tính
  trên hybrid qua local-support filter. Paired delta dùng cùng donor nếu cả
  top-ranked và random variant đều nằm dưới P95. LIME dùng 500 perturbation
  nội bộ cho mỗi fit; chúng không được dùng làm mẫu đánh giá.

Nhóm tương quan trong manifest được tính từ train split; scaler và model
không được fit lại. Runner kiểm lại hash split và Stage 2 artifact trước mỗi
lượt. Có 15 JSON receipt (5 × 3), per-seed CSV và summary kèm hash trong
[artifact directory](results/e6-dependency-block-cicids/).

## Kết quả

Giá trị là mean ± sample SD giữa 5 model seed sau khi lấy trung bình 3 LIME
seed trong từng model. SD không phải confidence interval. “Ngoài P95” đo tỷ
lệ hybrid bị local-support proxy loại. Paired score delta là chênh lệch
`|p(anchor) − p(variant)|` giữa top-ranked và random trên các donor được cả
hai phía chấp nhận.

| Explainer | Top ngoài P95 (%) | Random ngoài P95 (%) | Top − random (điểm %) | Δ xác suất top | Δ xác suất random | Paired Δ xác suất | Donor paired được nhận / 8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| TreeSHAP Stage 1 | 9,65 ± 1,32 | 8,72 ± 1,42 | +0,93 ± 1,32 | 0,226 ± 0,014 | 0,188 ± 0,009 | +0,039 ± 0,004 | 6,92 ± 0,16 |
| TabNet masks Stage 2 | 8,94 ± 3,39 | 9,67 ± 1,89 | −0,73 ± 1,77 | 0,090 ± 0,020 | 0,077 ± 0,008 | +0,019 ± 0,023 | 6,91 ± 0,25 |
| LIME Stage 2 | 10,66 ± 1,31 | 9,94 ± 1,44 | +0,72 ± 1,59 | 0,094 ± 0,018 | 0,078 ± 0,007 | +0,019 ± 0,015 | 6,81 ± 0,15 |

Trong phần được bộ lọc chấp nhận, thay block do explainer chọn thường làm
xác suất mục tiêu đổi nhiều hơn baseline random; paired delta trung bình
dương ở cả ba explainer. Tuy vậy mức tăng này không lớn đồng đều qua seed,
đặc biệt masks có SD cao. Tỷ lệ ngoài P95 của top-ranked cũng không thấp hơn
random nhất quán: TreeSHAP và LIME cao hơn nhẹ, masks thấp hơn. Còn khoảng
9–11% donor hybrid bị loại trong từng phương pháp.

**Kết luận giới hạn:** có tín hiệu độ nhạy theo nhóm XAI trên các hybrid gần
validation hơn, nhưng không chứng minh top attribution là nguyên nhân, không
xác nhận faithfulness đầy đủ, và không xác nhận quan hệ thống kê có điều kiện
như một estimator cPFI. P95 khoảng cách là proxy trên feature vector; không
kiểm protocol, sequence, thời gian hay ràng buộc liên trường. Test split đã
được xem và Infiltration chỉ có 11 anchor. Chưa có phép perturbation được
chứng minh bảo toàn cấu trúc packet/flow, reviewer SOC hoặc capture độc lập.

## Artifact và chạy lại

`summary.csv` có mean/SD, `per-model-seed.csv` có giá trị theo seed, `manifest.json`
bind 15 run JSON bằng SHA-256, code, package versions và split. Mỗi run cũng
ghi ngưỡng nhóm, hashes, support, tỷ lệ biến thể được chấp nhận và score
change.

```sh
scripts/local.sh run python Framework/e6_donor_plausibility.py \
  --dataset cicids-2017 \
  --prepared-dir /work/e6-conditional-cicids/isolation/cic-seed42/prepared \
  --stage1-dir /work/e6-conditional-cicids/isolation/cic-seed42/experiment/cicids-2017/stage1/seed42 \
  --e2-root /work/e6-conditional-cicids/isolation/cic-seed42/experiment \
  --out /work/e6-conditional-cicids/results-v2/cicids-model42-lime42.json \
  --dependency-blocks --model-seed 42 --lime-seed 42

scripts/local.sh run python Framework/e6_dependency_block_report.py \
  --input-dir /work/e6-conditional-cicids/results-v2 \
  --out-dir /work/e6-conditional-cicids/summary-v2
```
