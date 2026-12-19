# E6 · Bảng so sánh chuẩn hóa theo stage và nguồn

Bảng dưới đây đối chiếu các phép E6 trên anchor thật đã có receipt cho ba
nguồn trong phạm vi nghiên cứu. Nó không gộp E6 với transfer capture ngoài,
packetization sensitivity, donor-block proxy hay kết quả pilot. Mọi phép đo
dùng lại split đã nghiên cứu; đây không phải holdout capture/session mới.

## Fidelity cục bộ trên neighbor thật

MAE là sai số tuyệt đối giữa surrogate LIME và xác suất mục tiêu của model trên
24 vector validation thật gần anchor. Baseline luôn trả xác suất tại anchor.
Lợi thế được định nghĩa là `baseline MAE − LIME MAE`; số dương nghĩa LIME sai
số thấp hơn baseline. Giá trị là mean ± sample SD của năm model-seed means
(42–46), không phải confidence interval.

| Stage / dataset | Anchor | LIME | LIME MAE | Baseline MAE | Lợi thế | R² fit trên perturbation LIME |
|---|---:|---|---:|---:|---:|---:|
| Stage 1 · NSL-KDD | 150 | Grouped | 0,2436 ± 0,0000 | 0,4002 ± 0,0000 | +0,1566 ± 0,0000 | 0,3078 ± 0,0000 |
| Stage 1 · CICIDS-2017 | 191 | Standard | 0,6304 ± 0,0050 | 0,2123 ± 0,0027 | −0,4181 ± 0,0067 | 0,0850 ± 0,0024 |
| Stage 1 · SIMARGL2021 public v1 `LABEL` grouped-vector | 90 | Grouped | 0,6402 ± 0,0262 | 0,0752 ± 0,0032 | −0,5649 ± 0,0246 | 0,0947 ± 0,0235 |
| Stage 2 · NSL-KDD | 150 | Grouped | 0,3521 ± 0,0378 | 0,3361 ± 0,0189 | −0,0160 ± 0,0400 | 0,2351 ± 0,0581 |
| Stage 2 · NSL-KDD | 150 | Standard | 0,3763 ± 0,0508 | 0,3361 ± 0,0189 | −0,0402 ± 0,0547 | 0,3285 ± 0,1005 |
| Stage 2 · CICIDS-2017 | 191 | Standard | 0,4522 ± 0,0359 | 0,1320 ± 0,0268 | −0,3202 ± 0,0382 | 0,1389 ± 0,0266 |

LIME vượt baseline ở Stage 1 NSL-KDD; ở CICIDS và SIMARGL sai số aggregate
cao hơn baseline. Stage 2 LIME cũng không vượt baseline aggregate ở ba cấu
hình được đo. R² mô tả độ khớp trên perturbation do LIME sinh, không thay thế
MAE trên neighbor thật.

## Agreement, stability và latency

Jaccard là top-5 overlap. Ở Stage 1, cột agreement so LIME với TreeSHAP; ở
Stage 2, so LIME với TabNet masks. Stability đo overlap giữa các LIME seed
trong cùng model. Latency là thời gian giải thích trung bình mỗi anchor, lấy
mean ± sample SD của năm model-seed means.

| Stage / dataset / LIME | Anchor | Agreement Jaccard | Stability Jaccard qua LIME seed | LIME ms/anchor | TreeSHAP ms/anchor |
|---|---:|---:|---:|---:|---:|
| Stage 1 · NSL-KDD / grouped | 150 | 0,2580 ± 0,0000 | 0,3260 ± 0,0000 | 451,5 ± 2,9 | 3,56 ± 1,00 |
| Stage 1 · CICIDS-2017 / standard | 191 | 0,2729 ± 0,0072 | 0,3684 ± 0,0043 | 167,2 ± 4,1 | 4,38 ± 1,52 |
| Stage 1 · SIMARGL2021 public v1 `LABEL` grouped-vector | 90 | 0,3597 ± 0,0032 | 0,4383 ± 0,0451 | 115,8 ± 3,0 | 3,91 ± 0,35 |
| Stage 2 · NSL-KDD / grouped | 150 | 0,2207 ± 0,0356 | 0,4231 ± 0,0449 | 474,5 ± 7,3 | — |
| Stage 2 · NSL-KDD / standard | 150 | 0,3027 ± 0,0212 | 0,6198 ± 0,0967 | 1.426,1 ± 24,6 | — |
| Stage 2 · CICIDS-2017 / standard | 191 | 0,2998 ± 0,0326 | 0,4616 ± 0,0176 | 158,1 ± 4,4 | — |

Stage 1 NSL/CICIDS receipts use a CPU PyTorch build; Stage 2 receipts explicitly
record `accelerator=CPU`, `inference_device=cpu`, and `torch=2.14.1+cpu`.
SIMARGL grouped-vector receipt records `torch=2.14.1+cu130`; its accelerator
model is not consistently recorded. Therefore latency is specific to each
recorded runtime and should not be treated as a hardware-neutral ranking or an
SLA. These receipt-derived values supersede earlier timing figures in
[`e6-real-neighbors.md`](e6-real-neighbors.md).

## Feature-deletion sensitivity

This is a distinct metric: mean absolute score change after replacing the
explainer's top-5 groups minus the change from 20 random group replacements.
Positive values show score sensitivity to the selected groups under that
replacement. They do not establish operational faithfulness or causality;
median/mode replacement can create hybrid rows.

| Dataset | Stage 1 TreeSHAP | Stage 1 LIME | Stage 2 masks | Stage 2 LIME |
|---|---:|---:|---:|---:|
| NSL-KDD | +0,347 ± 0,005 | +0,219 ± 0,005 | +0,450 ± 0,038 | +0,329 ± 0,036 grouped; +0,465 ± 0,089 standard |
| CICIDS-2017 | +0,311 ± 0,009 | +0,070 ± 0,008 | +0,267 ± 0,078 | +0,377 ± 0,063 |
| SIMARGL2021 public v1 `LABEL` grouped-vector | +0,245 ± 0,071 | +0,224 ± 0,075 | — | — |

## Receipts and limits

- Stage 1 NSL/CICIDS: [NSL receipt](results/e6-stage1-real-neighbors-nsl.json), [CICIDS receipt](results/e6-stage1-real-neighbors-cicids.json).
- Stage 1 SIMARGL grouped-vector: [corrected result](results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json), [correction receipt](results/e6-stage1-simargl-grouped-vector/metadata-correction-receipt.json), [report](e6-simargl-grouped-vector-stage1.md).
- Stage 2: [NSL receipt](results/e6-nsl-real-neighbors-30-per-class-multiseed.json), [CICIDS receipt](results/e6-cicids-real-neighbors-30-per-class-multiseed.json).
- Deletion protocol and source aggregates: [E6 feature-deletion report](e6-deletion-ablation.md).

The five model seeds reuse the same split and anchors; they are not five
independent holdouts. Validation neighbors were used during model development,
and LIME fits locally on synthetic perturbations even though fidelity is scored
on real rows. Results support only these local comparisons. Structural
packet-level faithfulness, independent labels, capture/session generalization,
SOC utility and production SLA remain unproven.
