# E6: LIME có bám theo TabNet trên các bản ghi mạng thật không?

Các metric giữa Stage 1/Stage 2 và ba nguồn được chuẩn hóa trong [bảng so sánh E6](e6-cross-stage-summary.md); bảng này lấy mean/SD từ receipts hiện hành và phân biệt fidelity, agreement, latency với feature-deletion sensitivity.

Pilot E6 cũ đo R² của LIME trong lân cận *do chính LIME sinh ra*. Ở đây
điểm kiểm là xác suất TabNet trên **các bản ghi validation thật, không thay
giá trị cột**. So với đối chứng rất đơn giản: luôn trả xác suất TabNet tại
chính cảnh báo đang giải thích. Phép kiểm này chỉ đo độ trung thành cục bộ
của giải thích Stage 2, không đo phát hiện xâm nhập, nguyên nhân hay khả năng
giảm báo giả.

**Kết luận Stage 2 cho demo:** trên mẫu phân tầng này, LIME thường có sai số lớn
hơn đối chứng hằng ở cả năm seed model trên cả hai tập. Gộp nhóm one-hot
giảm MAE trung bình ở NSL nhưng chưa vượt đối chứng. Vì vậy không dùng
điểm LIME thay xác suất TabNet, không diễn giải nó như nguyên nhân; cho
người xem thấy rõ đây là xấp xỉ cục bộ. Không suy ra LIME luôn kém:
riêng các mẫu U2R và Infiltration có lợi thế trung bình dương, mỗi nhóm
chỉ sáu cảnh báo.

## Cách chạy và cách tính

- Giữ nguyên Stage 1 seed 42 và ngưỡng chọn trên validation (ngân sách
  1%). Từ các dòng test đã qua gate, lấy ngẫu nhiên cố định tối đa sáu dòng
  mỗi nhãn thật (seed 101): **30 NSL-KDD**, **42 CICIDS-2017**; trong đó
  mỗi tập có 6 cảnh báo giả. NSL là KDDTest+ chính thức; CICIDS là split
  theo dòng, **không** phải giữ ngày hay kiểm chuyển nguồn 2018.
- Giữ nguyên cùng các cảnh báo, các neighbor và 512 dòng train thật làm
  background cho năm model Stage 2 TabNet k-Means SMOTE (seed 42–46, không
  train lại). Khớp fingerprint split, thứ tự cột/nhãn, điểm routing và
  kiểm điểm model nạp lại trên các test anchor có nhãn thật là Attack so
  với output E2 đã lưu. Lớp mục tiêu là lớp attack mà mỗi model thực sự
  dự đoán tại anchor (JSON có support/MAE theo cả nhãn thật và lớp đích, kể cả lớp đích không được chọn); không đổi lớp khi đánh giá các neighbor.
- Chọn tối đa 8.192 validation rows đã qua cùng gate, không dùng nhãn
  hay điểm Stage 2 để chọn; khử trùng vector trong pool, loại vector bằng
  anchor, lấy 24 vector gần nhất. Khoảng cách là trung bình đóng góp theo
  **nhóm**: categorical khớp/không khớp; số học dùng độ lệch tuyệt đối
  chia IQR của background train (khi IQR=0 dùng miền biến thiên, rồi 1),
  chặn từng giá trị ở 1. Thứ tự tie là thứ tự pool đã xáo theo seed cố định.
  Khoảng cách không chứng minh sự gần gũi nghiệp vụ; cùng một neighbor có
  thể được dùng ở nhiều cảnh báo. Validation từng tham gia chọn mô hình;
  không coi các neighbor là một nguồn dữ liệu hoàn toàn độc lập.
- LIME dùng 3 seed (42–44), 500 perturbation/fit, top-5. **Chỉ bộ đánh giá**
  không tạo record lai. LIME thường vẫn fit trên mẫu nhân tạo; grouped LIME
  NSL gộp ba nhóm one-hot protocol/service/flag khi fit rồi mở lại đúng schema.
  Điều này không đảm bảo ràng buộc liên trường. CICIDS có 15 cột số, không
  có biến thể grouped. Tính lại output surrogate từ đúng intercept, trọng
  số và bin/category của LIME, kiểm khớp local prediction tại anchor;
  không ép output vào [0,1] để che sai số.
- MAE là sai số xác suất tuyệt đối, không phải phần trăm dự báo sai. Mỗi
  anchor lấy trung bình qua 24 neighbor, rồi qua 3 explainer seed, các
  anchor và cuối cùng 5 model seed với trọng số bằng nhau. **Lợi thế =
  MAE đối chứng − MAE LIME**, dương là LIME tốt hơn. Khoảng trong ngoặc
  là min–max của *trung bình theo model seed*, không phải khoảng tin cậy.
  Các cảnh báo được cân bằng theo lớp, không đại diện tần suất thực tế.

## Kết quả

### Mẫu mở rộng 30 alert mỗi nhãn, năm model seed

Đây là lần chạy mở rộng trên cùng protocol, không train lại model. Giữ gate
Stage 1 seed 42 và ngưỡng đã chọn trên validation; anchor lấy từ test rows
qua gate theo seed 101. Mỗi anchor được dùng cho cả năm model seed 42–46,
LIME seeds 42–44. NSL có **150 anchor (30 mỗi nhãn)**; CICIDS có **191**,
trong đó Infiltration chỉ có 11 alert routed. Cả hai bảng là mẫu cân bằng
theo nhãn trong split test hiện có, không phải test độc lập mới.

| Dataset / LIME | MAE LIME | MAE đối chứng | Lợi thế trung bình (min–max model seed) | Jaccard qua seed LIME | R² fit nội bộ | Latency mean ± SD / dòng |
|---|---:|---:|---:|---:|---:|---:|
| NSL-KDD / grouped | 0,352 | 0,336 | -0,016 (-0,068 đến 0,034) | 0,423 | 0,235 | 475 ± 7 ms |
| NSL-KDD / standard | 0,376 | 0,336 | -0,040 (-0,103 đến 0,026) | 0,620 | 0,329 | 1.426 ± 25 ms |
| CICIDS-2017 / standard | 0,452 | 0,132 | -0,320 (-0,356 đến -0,256) | 0,462 | 0,139 | 158 ± 4 ms |

MAE, Jaccard và R² là trung bình đều theo năm model seed; min–max là range
của năm lợi thế seed, không phải khoảng tin cậy. Latency được tính từ các
receipt mở rộng: mean thời gian mỗi anchor trong từng model seed, rồi mean ±
sample SD qua năm seed. Hai receipt hiện hành ghi accelerator CPU, inference
CPU và `torch 2.14.1+cpu`; các số cũ 408/1.212/152 ms và mô tả T4 ở bản trước
không khớp receipt này, nên đã thay. Latency này không phải SLA. Trên
aggregate mẫu mở rộng, đối chứng hằng tại anchor có MAE thấp hơn LIME cho cả
ba biến thể. Riêng U2R NSL và Infiltration CICIDS có lợi thế trung bình dương,
thế dương theo nhãn thật, nhưng mẫu số lần lượt 30 và 11; không khái quát hóa
kết quả nhóm nhỏ. Ngoài latency, các metric chung sai khác tối đa
**1,49×10⁻⁷** so với receipt CPU trước đó; model, split, gate, anchor và seed
được giữ nguyên.

| Dataset / LIME | DoS / DoS-DDoS | Normal / BENIGN | Probe | R2L | U2R | Bot | Brute Force | Infiltration | PortScan | Web Attack |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NSL-KDD / grouped | -0,230 | -0,003 | -0,101 | -0,138 | 0,392 | — | — | — | — | — |
| NSL-KDD / standard | -0,228 | -0,034 | -0,137 | -0,186 | 0,384 | — | — | — | — | — |
| CICIDS-2017 / standard | -0,412 | — | — | — | — | -0,378 | -0,550 | 0,332 | -0,312 | -0,270 |

Các ô là lợi thế MAE trung bình qua model seed theo nhãn thật; mỗi lớp CICIDS
có 30 anchor ngoại trừ Infiltration có 11. Dấu dương nghĩa là LIME giảm MAE
so với đối chứng.

Độ nhạy trùng vector cho run mở rộng: NSL có 2/150 anchor và 3/1.226 vector
neighbor duy nhất từng xuất hiện trong train; CICIDS có 11/191 anchor và
115/1.785 neighbor duy nhất. Novel sensitivity còn 148 anchor NSL và 180
CICIDS. Đây là đối chiếu vector đầu vào chính xác, không kiểm tra rò rỉ theo
session/capture; vector neighbor vẫn có thể dùng lại giữa các anchor.

Artifact đầy đủ, có fingerprint nguồn và support theo nhãn/model:
[NSL-KDD 30/lớp](results/e6-nsl-real-neighbors-30-per-class-multiseed.json) ·
[CICIDS-2017 30/lớp](results/e6-cicids-real-neighbors-30-per-class-multiseed.json).
Hai artifact dùng các Core bundle local đã xác minh manifest cho từng seed.
Phần dưới là pilot 6/lớp lịch sử, giữ lại để so sánh; không gộp mẫu số với
kết quả mở rộng.

| Dataset / LIME | MAE LIME | MAE đối chứng | Lợi thế (min–max) | Jaccard qua seed LIME | Jaccard với masks |
|---|---:|---:|---:|---:|---:|
| nsl-kdd / grouped | 0,364 | 0,308 | -0,056 (-0,098 đến 0,053) | 0,408 | 0,219 |
| nsl-kdd / standard | 0,407 | 0,308 | -0,099 (-0,138 đến -0,007) | 0,595 | 0,268 |
| cicids-2017 / standard | 0,453 | 0,139 | -0,314 (-0,368 đến -0,225) | 0,475 | 0,330 |

Jaccard đo giao/hợp các nhóm top-k; không so dấu với masks vô hướng. Dưới
đây chỉ so **các cặp model có cùng lớp đích trên cùng anchor**, dùng seed
LIME đầu tiên để không trộn nhiễu từ hai nguồn. Thời gian là mean giải
thích một dòng, CPU một thread, không bao gồm load/đọc dữ liệu, không phải SLA.

| Dataset / LIME | Cặp cùng đích / mọi cặp | Jaccard qua model seed | Latency | R² fit nội bộ (mean) | Warnings khi fit |
|---|---:|---:|---:|---:|---:|
| nsl-kdd / grouped | 219/300 | 0,195 | 191 ms | 0,177 | 40 |
| nsl-kdd / standard | 219/300 | 0,329 | 544 ms | 0,247 | 59 |
| cicids-2017 / standard | 338/420 | 0,355 | 66 ms | 0,172 | 0 |

| Dataset / LIME | Lợi thế theo nhãn thật (mỗi nhãn 6 test anchor) |
|---|---|
| nsl-kdd / grouped | DoS: -0,069 ; Normal: -0,176 ; Probe: -0,095 ; R2L: -0,191 ; U2R: 0,249 |
| nsl-kdd / standard | DoS: -0,155 ; Normal: -0,225 ; Probe: -0,119 ; R2L: -0,222 ; U2R: 0,226 |
| cicids-2017 / standard | BENIGN: -0,235 ; Bot: -0,297 ; Brute Force: -0,465 ; DoS/DDoS: -0,492 ; Infiltration: 0,198 ; PortScan: -0,367 ; Web Attack: -0,542 |

### E6 bổ sung: Stage 1 LIME trên neighbor thật

Phép đo bổ sung này giải thích `P(Attack)` của LightGBM Stage 1. Nó dùng
cùng seed-42 gate cố định để chọn alert test và chọn validation neighbor,
nhưng đánh giá riêng từng model seed 42–46. Mỗi lớp thật lấy tối đa 30 alert
đã qua gate: **150 NSL** (30 mỗi lớp) và **191 CICIDS** (Infiltration chỉ có
11). Mỗi alert có 24 vector validation thật gần nhất và 512 vector train thật
làm background. LIME dùng 3 seed (42–44), 500 perturbation, top-5; NSL gộp
nhóm one-hot khi fit.

Fidelity là MAE giữa surrogate LIME và `P(Attack)` của đúng Stage 1 model
trên 24 neighbor thật, so với đối chứng hằng bằng `P(Attack)` tại anchor.
LIME cũng được so top-5 theo trị tuyệt đối với TreeSHAP trên **raw margin**;
Jaccard chỉ là mức trùng thứ hạng, không nói hai phương pháp giải thích cùng
một đại lượng. TreeSHAP được kiểm additivity; sai số lớn nhất dưới
`7e-14`. Latency LIME và TreeSHAP được đo riêng trên CPU.

| Dataset / LIME | LIME MAE | Hằng tại anchor | Lợi thế MAE | TreeSHAP Jaccard | Jaccard giữa seed LIME | LIME ms/alert | TreeSHAP ms/alert |
|---|---:|---:|---:|---:|---:|---:|---:|
| NSL-KDD / grouped | 0,2436 ± 0,0000 | 0,4002 ± 0,0000 | **+0,1566 ± 0,0000** | 0,258 | 0,326 | 451,5 ± 2,9 | 3,56 ± 1,00 |
| CICIDS-2017 / standard | 0,6304 ± 0,0050 | 0,2123 ± 0,0027 | **−0,4181 ± 0,0067** | 0,273 | 0,368 | 167,2 ± 4,1 | 4,38 ± 1,52 |

Giá trị là trung bình ± sample SD qua năm model seed; latency dùng receipt
hiện hành và có thể khác timing ở snapshot trước. SD bằng 0 ở NSL fidelity
vì năm seed cho cùng score và giải thích trên các anchor này. Jaccard giữa
model seed trung bình **1,000** ở NSL và **0,674** ở CICIDS (4 seed khác
seed 42 được so với những seed trước). NSL LIME vượt đối chứng hằng aggregate;
CICIDS kém đối chứng rõ rệt ở cả năm seed. R² fit trên perturbation LIME chỉ
0,308 ở NSL và 0,085 ở CICIDS; đây không thay MAE trên neighbor thật.

| Dataset / true class | Anchor support | Lợi thế MAE LIME |
|---|---:|---:|
| NSL / DoS | 30 | −0,0665 |
| NSL / Normal (false alert) | 30 | +0,3241 |
| NSL / Probe | 30 | +0,0579 |
| NSL / R2L | 30 | +0,3889 |
| NSL / U2R | 30 | +0,0787 |
| CICIDS / BENIGN (false alert) | 30 | −0,1295 |
| CICIDS / Bot | 30 | −0,1098 |
| CICIDS / Brute Force | 30 | −0,7418 |
| CICIDS / DoS/DDoS | 30 | −0,8102 |
| CICIDS / Infiltration | 11 | −0,3412 |
| CICIDS / PortScan | 30 | −0,8491 |
| CICIDS / Web Attack | 30 | +0,1033 |

Lợi thế lớp là trung bình qua model seed; alert Normal/BENIGN là false alert
được giải thích ở binary gate, không phải attack subtype đúng. Nhóm Web
Attack có lợi thế dương nhưng support 30; Infiltration chỉ 11. Không dùng
các ngoại lệ nhỏ làm kết luận tổng quát.

Artifact theo từng model seed, bundle/model/threshold/score hashes, support,
source hashes, thời gian và cảnh báo:
[NSL](results/e6-stage1-real-neighbors-nsl.json) ·
[CICIDS](results/e6-stage1-real-neighbors-cicids.json). Bảng/hình được tái
tạo bởi `Framework/report_research.py` với hai cờ `--e6-stage1-nsl` và
`--e6-stage1-cicids`.

Tái chạy trên bundles Core đã kiểm receipt, từ gốc repo:

```sh
scripts/local.sh run python Framework/e6_stage1_real_neighbors.py \
  --dataset nsl-kdd --prepared-dir /work/nsl-seed42/prepared \
  --stage1-dir /work/nsl-seed42/experiment/nsl-kdd/stage1/seed42 \
  --core-bundles-root /work --out /work/e6-stage1-real-neighbors-nsl.json
scripts/local.sh run python Framework/e6_stage1_real_neighbors.py \
  --dataset cicids-2017 --prepared-dir /work/cic-seed42/prepared \
  --stage1-dir /work/cic-seed42/experiment/cicids-2017/stage1/seed42 \
  --core-bundles-root /work --out /work/e6-stage1-real-neighbors-cicids.json
```

Mặc định khóa năm model seed, ba LIME seed, 30 alert/lớp tối đa, 24 neighbor,
512 train background, 500 perturbation và top-5. Muốn dùng dữ liệu khác, tạo
bundle mới riêng và ghi nhận đó là lần chạy mới; không ghi đè kết quả đã công bố.
Trong chuỗi tự động E1–E6, truyền `--core-bundles-root` vào
`scripts/run_study.py` để thêm cả Stage 1 audit cùng E6 Stage 2. Khi có cờ này, cả hai dùng
gate Core seed 42 và khai báo đủ năm bundle seed 42–46 trong receipt.

Kiểm vector đầu vào chính xác ghi nhận **0/150** anchor và **3/1.296**
neighbor khác nhau của NSL từng có trong train; CICIDS là **6/191** anchor
và **104/1.632** neighbor. Đây chỉ là kiểm trùng vector, không phát hiện
trùng theo session hoặc capture.

**Giới hạn bổ sung:** đây vẫn là split test/validation đã dùng trong các
nghiên cứu trước, không phải capture độc lập. Khoảng cách neighbor mô tả
tương đồng vector theo chuẩn hóa train, không đảm bảo gần về nghiệp vụ.
LIME fit trên perturbation tổng hợp, dù fidelity được chấm trên vector thật.
Không có đánh giá SOC hay SLA. SIMARGL đã có E6 Stage 1 LIME trên 90 anchor,
đối chiếu TreeSHAP và receipt riêng, nhưng chỉ trên public-LABEL với split E1
đã dùng; xem [báo cáo SIMARGL Stage 1](e6-simargl-public-stage1.md). Stage 2
SIMARGL không nằm trong thiết kế ban đầu: nguồn này được dành cho Stage 1 và
giải thích cảnh báo do chỉ có hai nhóm tấn công; đây không phải thiếu sót so
với phạm vi gốc. Báo cáo E6 hiện có số liệu theo các phương pháp và tầng áp
dụng trong thiết kế gốc; kết quả đối chứng còn trái chiều và không chứng minh
operational faithfulness trên capture mới.

### E6 bổ sung: thay nhóm đặc trưng bằng donor thật

Trên đúng mẫu full Stage 2 (150 NSL, 191 CICIDS), lấy 8 donor ngẫu nhiên
cố định từ 24 hàng xóm validation thật gần nhất. Với từng anchor và top-5
nhóm do LIME xếp hạng, thay các giá trị nhóm tương ứng bằng giá trị của mỗi
donor rồi đo độ đổi tuyệt đối của xác suất lớp attack mà TabNet dự đoán tại
anchor. Đối chứng thay cùng số nhóm được chọn ngẫu nhiên. Mỗi anchor lấy
trung bình qua 8 donor và 3 LIME seed; tiếp đó tổng hợp đều qua anchor và
5 model seed. Bảng JSON/CSV còn lưu chênh lệch tuyệt đối theo cặp và độ giảm
xác suất có hướng.

| Dataset / LIME | Anchor | Top-5: đổi tuyệt đối | Random: đổi tuyệt đối | Paired abs delta | Top-5: giảm có hướng |
|---|---:|---:|---:|---:|---:|
| NSL-KDD / grouped | 150 | 0,2024 ± 0,0223 | 0,0754 ± 0,0079 | 0,1269 ± 0,0251 | 0,1831 ± 0,0278 |
| NSL-KDD / standard | 150 | 0,2376 ± 0,0306 | 0,0597 ± 0,0093 | 0,1779 ± 0,0288 | 0,2168 ± 0,0362 |
| CICIDS-2017 / standard | 191 | 0,0920 ± 0,0153 | 0,0501 ± 0,0074 | 0,0419 ± 0,0146 | 0,0821 ± 0,0198 |

Giá trị là mean ± sample SD trên năm model seed. Top-5 làm xác suất đổi nhiều
hơn random trong cả ba biến thể; E6 fidelity vẫn kém đối chứng hằng cho
aggregate Stage 2. Đây là **stress test độ nhạy theo nhóm**, không phải can
thiệp hợp lệ trên lưu lượng mạng: ghép giá trị nhóm từ các dòng khác nhau có
thể phá ràng buộc liên trường. Chênh lệch lớn hơn random gợi ý model nhạy hơn
với nhóm LIME chọn trong phép thay thế đã định; nó không chứng minh attribution
đúng, nguyên nhân hay giá trị cảnh báo với SOC.

Lượt full chạy trên Colab **Tesla T4**, Torch `2.14.1+cu130`, NumPy `2.4.6`,
scikit-learn `1.6.1`, LIME `0.2.0.1`; device và fingerprint source được ghi
trong JSON. Report verifier kiểm đủ hash source, 5 model seed, 8 donor/anchor,
support và xuất thêm hình donor. Xem [runbook Colab GPU](colab-gpu.md).

### E6 bổ sung: kiểm tra khoảng cách của donor hybrid tới dữ liệu thật

Donor replacement trên ghép một phần đặc trưng của anchor với một hàng khác.
Để đo giới hạn này rõ hơn, chẩn đoán bổ sung lấy các test anchor và donor đã
khóa theo cùng seed 101, 24 validation neighbors, tám donor/anchor, nhưng chỉ
dùng model seed 42 và LIME seed 42. Với mỗi anchor, ngưỡng cục bộ là P95 của
khoảng cách nearest-neighbor leave-one-out trong chính 24 hàng validation
thật; hybrid bị đánh dấu ngoài vùng hỗ trợ khi nearest distance tới 24 hàng
đó vượt ngưỡng. Khoảng cách là clipped groupwise L1, scale số học lấy IQR từ
train background; one-hot/category được so khớp chính xác.

| Dataset / ranking | Hybrid top-k ngoài vùng hỗ trợ | Hybrid random ngoài vùng hỗ trợ | Test anchor ngoài vùng hỗ trợ |
|---|---:|---:|---:|
| NSL-KDD / TreeSHAP | 40,8% | 52,8% | 58,0% |
| NSL-KDD / TabNet masks | 47,0% | 52,8% | 58,0% |
| NSL-KDD / LIME thường | 51,9% | 53,7% | 58,0% |
| NSL-KDD / LIME nhóm | 48,1% | 52,8% | 58,0% |
| CICIDS-2017 / TreeSHAP | 11,9% | 18,6% | 14,1% |
| CICIDS-2017 / TabNet masks | 16,6% | 19,0% | 14,1% |
| CICIDS-2017 / LIME thường | 11,0% | 18,6% | 14,1% |

Trong metric proximity này, top-k hybrid ít bị đánh dấu hơn nhóm thay ngẫu
nhiên cho mọi phương pháp trong mẫu; nhưng còn **40,8–51,9%** top-k hybrid
NSL và **11,0–16,6%** CICIDS vượt ngưỡng cục bộ. Tỷ lệ test anchor cũng cao
ở NSL. Đây là mô tả cho một model/LIME seed; donor/anchor không phải quan sát
độc lập. Kết quả không xác nhận hybrid hợp lệ theo giao thức hoặc ràng buộc
cross-feature, và không thay một phép faithfulness can thiệp bảo toàn cấu
trúc. LIME cũng phát 12 `LinAlgWarning` về ma trận fit ill-conditioned trên
NSL trong lượt này, và 0 trên CICIDS; số cảnh báo cùng SHA-256 của log nguồn
được ghi trong artifact tổng hợp. Vì vậy
donor test vẫn chỉ là stress test, còn ranking của lượt NSL cần đọc cùng
cảnh báo fit này.

Aggregate JSON có split/model/source hashes và giới hạn tại
[e6-donor-plausibility-seed42.json](results/e6-donor-plausibility-seed42.json);
không lưu vector hay số đo theo từng dòng. Chạy lại riêng lẻ sau khi tạo
isolated copies của bundle để tránh ghi vào hardlink gốc:

```sh
ditto .local/runs/nsl-seed42 .local/runs/e6-donor-plausibility/isolation/nsl-seed42
scripts/local.sh run python Framework/e6_donor_plausibility.py \
  --dataset nsl-kdd \
  --prepared-dir /work/e6-donor-plausibility/isolation/nsl-seed42/prepared \
  --stage1-dir /work/e6-donor-plausibility/isolation/nsl-seed42/experiment/nsl-kdd/stage1/seed42 \
  --e2-root /work/e6-donor-plausibility/isolation/nsl-seed42/experiment \
  --out /work/e6-donor-plausibility-nsl-replay.json
```

### Độ nhạy với vector trùng qua split

Đối chiếu **giá trị vector đầu vào chính xác** trong train gốc, không so ID:
giữ anchor chưa từng xuất hiện trong train và chỉ giữ các neighbor chưa từng
xuất hiện trong train cho kiểm phụ dưới đây. Số lượt neighbor không phải số
quan sát độc lập: một vector có thể phục vụ nhiều anchor. Đây không phải
chứng minh hoặc loại trừ rò rỉ theo capture/session.

| Dataset / LIME | Anchor gặp trong train / tổng | Neighbor khác nhau gặp trong train / tổng | Anchor / lượt neighbor còn lại | Lợi thế trên tập phụ |
|---|---:|---:|---:|---:|
| nsl-kdd / grouped | 2/30 | 3/469 | 28 / 667 | -0,038 |
| nsl-kdd / standard | 2/30 | 3/469 | 28 / 667 | -0,078 |
| cicids-2017 / standard | 2/42 | 61/679 | 40 / 917 | -0,313 |

- **nsl-kdd / grouped:** trong 95/150 cặp anchor–model, đối chứng hằng có MAE thấp hơn LIME (sau lấy trung bình 3 seed LIME).
- **nsl-kdd / standard:** trong 98/150 cặp anchor–model, đối chứng hằng có MAE thấp hơn LIME (sau lấy trung bình 3 seed LIME).
- **cicids-2017 / standard:** trong 177/210 cặp anchor–model, đối chứng hằng có MAE thấp hơn LIME (sau lấy trung bình 3 seed LIME).

**Giới hạn:** không gộp hơn một nghìn lượt fit thành hơn một nghìn cảnh
báo độc lập. JSON giữ support thật theo lớp, theo model và số warning
theo loại (đặc biệt các cảnh báo điều kiện số của Ridge trên NSL). Báo giả
không có “loại tấn công đúng”; chỉ so surrogate với hàm model, không gán
nhãn attack thật. Không dùng điểm test ở đây để sửa ngưỡng hay tinh chỉnh
cấu hình rồi báo như holdout mới. Chưa phủ tất cả phương pháp Stage 1/2 hoặc
có đánh giá chuyên gia SOC.

[Báo cáo pilot NSL](results/e6-real-neighbors-nsl-kdd.json) ·
[Báo cáo pilot CICIDS](results/e6-real-neighbors-cicids-2017.json).
Chỉ lưu thống kê và fingerprint artifact, không lưu ID cảnh báo, vector
từng dòng hay trọng số model.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python Framework/e6_real_neighbors.py --dataset nsl-kdd \
  --prepared-dir PREPARED_NSL --stage1-dir NSL_STAGE1_SEED42 \
  --e2-root E2_RUNS --core-bundles-root CORE_BUNDLES \
  --per-class 30 --out nsl-real-neighbors.json
# CORE_BUNDLES chứa nsl-seed42..46; cho CICIDS dùng cic-seed42..46
# cùng prepared/stage1 CICIDS. Bỏ cờ --core-bundles-root nếu dùng E2_RUNS cũ.
```

## SIMARGL2021 public-LABEL · Stage 1

Lượt Stage 1 SIMARGL public `LABEL` dưới đây là kết quả lịch sử trên split
trước grouped-vector; nó không phải split E1 hiện hành. Năm LightGBM seed được
dựng lại trong process riêng. Kết quả đúng split E1 grouped-vector được báo
riêng tại [E6 SIMARGL grouped-vector Stage 1](e6-simargl-grouped-vector-stage1.md)
(LIME MAE 0,6402 ± 0,0262; baseline 0,07523 ± 0,00321). Cả hai phép đo dùng
SIMARGL2021 public `LABEL`, không dùng sensor SIMARGL2022.

LIME MAE trên neighbor thật là **0,4494 ± 0,1007**, so với MAE đối chứng tại
anchor **0,0972 ± 0,0060**; lợi thế (đối chứng − LIME) **−0,3521 ± 0,1023**,
âm ở cả năm seed. R² nội bộ LIME trên perturbation tổng hợp là **0,1911 ±
0,0491**; top-5 Jaccard với TreeSHAP là **0,3664 ± 0,0147**, latency LIME
**106,6 ± 2,3 ms/anchor**, TreeSHAP **2,42 ± 0,34 ms/anchor**. TreeSHAP có
additivity max **5,42e-14**. Đây là bằng chứng LIME không bám xác suất model
trên neighbor thật tốt như đối chứng hằng trong protocol này; không phải điểm
detection, nguyên nhân hoặc holdout mới.

Chi tiết và giới hạn dữ liệu ở [protocol/kết quả SIMARGL](e6-simargl-public-stage1.md);
[receipt aggregate](results/e6-stage1-real-neighbors-simargl-public.json). Model
refit và score vector được giữ local; receipt không lưu dữ liệu từng dòng.
