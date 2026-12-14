# Tổng hợp kết quả nghiên cứu XAI-IDS

**Mốc bằng chứng: 14/12/2026. Trạng thái: bản tổng hợp kết quả hiện có, chưa nghiệm thu toàn bộ đề án.** Tài liệu nguồn, protocol và số liệu từng phép vẫn là căn cứ gốc; trang này giúp đọc nhanh kết quả và điều kiện còn mở. Không gộp pilot, ma trận full, holdout theo ngày và chuyển nguồn thành một loại bằng chứng.

## Kết luận chính

1. Pipeline hai tầng và Core CLI chạy được trên CPU local từ dữ liệu nguồn cho NSL-KDD và CICIDS-2017. Full software suite hiện tại đạt **219 test** (44,05 giây, 4 warning SciPy/TabNet). Demo mixed/clear, review flag, JSON/HTML và công bố quyết định trước XAI đã được kiểm. Core có tùy chọn detached worker; benchmark tải lặp ghi nhận response quyết định sớm hơn nhưng detect-only chậm khoảng 17% khi XAI chạy đồng thời. Core `train --resume` kiểm hash/receipt và tái sử dụng stage đã hoàn thành; resume giữa epoch TabNet chưa hỗ trợ.
2. Ở các split theo dòng đã đo, Stage 1 đạt mục tiêu FPR 1% trên validation nhưng FPR test NSL tăng lên **8,44%**; CICIDS có **13/35** lượt vượt 1% ở test. CICIDS giữ ngày cho FNR cao, và chuyển nguồn 2017→2018 bỏ sót hầu hết Attack. Vì vậy validation không đủ dự báo khả năng tổng quát hóa.
3. E2 cho thấy LightGBM attack-only đạt macro-F1 test cao nhất ở cả hai bộ trong ngân sách đã đo; TabNet+k-Means SMOTE có thể cải thiện một số lớp hiếm nhưng không thắng ổn định toàn bộ. E3 cũng không cho thấy hai tầng luôn hơn baseline một tầng.
4. E5 có full census TreeSHAP+masks+LIME trên NSL và CICIDS đủ 5 seed (56.960 và 129.023 alert), cùng TreeSHAP Stage 1 census 5 seed trên cả ba nguồn, trong đó SIMARGL là public-LABEL. CICIDS end-to-end macro-F1 **0,5406 ± 0,0356 SD**, LIME p50 R² trung bình giữa seed **0,2060 ± 0,0450 SD**; NSL LIME median R² dao động 0,035–0,538. Coverage không bảo đảm fidelity tốt. E6 Stage 2 LIME chuẩn kém baseline hằng aggregate trên hai tập; Stage 1 real-neighbor LIME vượt baseline ở NSL (+0,1566 ± 0,0000), nhưng kém mạnh ở CICIDS (−0,4181 ± 0,0067). SIMARGL public-LABEL Stage 1 mới cũng kém đối chứng trên neighbor thật (lợi thế **−0,3521 ± 0,1023**, 90 anchor, 5 seed); chưa có Stage 2 SIMARGL. Agreement top-5 với TreeSHAP ở NSL/CICIDS/SIMARGL là 0,258/0,273/0,366. Donor stress test Stage 2 trên Colab T4, dùng 8 neighbor thật mỗi anchor, cho paired delta top-5 trừ random **0,1269** (NSL grouped), **0,1779** (NSL standard) và **0,0419** (CICIDS standard); phép ghép nhóm có thể tạo flow không hợp lệ nên không chứng minh attribution/nhân quả. Chưa phủ mọi tầng/phương pháp hoặc capture độc lập. Không xem giải thích là nguyên nhân.
5. E1 đã đủ **105/105 lượt ma trận** theo nguồn người dùng chốt: NSL, CICIDS2017 và SIMARGL2021 public v1. Trên SIMARGL public-LABEL, LightGBM đạt test FPR **0,8707%**, FNR **0,0034%** trung bình 5 seed nhưng bỏ sót trung bình 1,2/299 Port Scanning; MLP, DNN và SVM bỏ sót 52%, 68% và 100% lớp này. Split ma trận ngẫu nhiên theo vector; strict holdout theo thời gian chỉ có 39 vector Attack mới, không có DoS ở validation/test. SIMARGL2022 sensor `ALERT` được báo riêng.

## Kết quả theo thực nghiệm

### E1 · chọn bộ phân loại Stage 1

NSL-KDD đã chạy **35/35** lượt full (7 mô hình × seed 42–46). Mọi mô hình vượt FPR test 1%; LightGBM có FPR **8,44%**, FNR **17,62%** trên 22.544 dòng test. CICIDS-2017 đã chạy **35/35** trên 925.918 dòng đã lọc/bỏ trùng; 13 lượt vượt FPR test 1%. RF có FPR **0,9863%**, FNR **0,0155%** trung bình; LightGBM có FPR **1,0281%**, FNR **0,0078%**. Đây là split ngẫu nhiên theo dòng, không phải giữ ngày.

SIMARGL public 2021 đã audit đủ **40.263.811** dòng. Ma trận public-LABEL nay đủ **35/35 lượt**, trên 1.264.245 vector nhất quán và duy nhất sau khi loại 2.773 nhóm nhãn mâu thuẫn. Curation xét nhãn cả archive trước split, loại 6.185.346 dòng (15,36%); metric tính unweighted trên vector duy nhất, không theo tần suất row. Split phân tầng ngẫu nhiên 60/10/30 có 34.897 DoS và **299 Port Scanning** ở test. LightGBM test FPR **0,8707%**, FNR **0,0034%**, F1 **0,9592** trung bình 5 seed; test Port Scanning bỏ sót 1,2/299 vector (0,40%). KNN có F1 tổng **0,9900** nhưng bỏ sót 33/299 Port Scanning; SVM bỏ sót toàn bộ. Bảng đầy đủ, support, SD và manifest ở [kết quả E1 SIMARGL](simargl-public-e1-full.md). Đây là split có điều kiện theo curation, ngẫu nhiên theo vector; không phải raw-row untouched holdout hoặc capture độc lập.

Kết quả trên khác phép strict theo thời gian: part 1–2 train, part 3 validation, part 4 test chỉ còn 39 vector Attack test mới và 75 vector Attack validation strict, toàn Port Scanning; DoS chỉ có ở train. Baseline LightGBM strict có FPR **1,1975%**, FNR **76,92%** trên vector test mới; nếu tính tần suất dòng nguồn, FPR lên **95,31%**. Vì không có DoS ở val/test, phép này không kiểm chuyển ngày đủ lớp. SIMARGL2022 v1 đã xác minh độc lập; preprocessing row split khớp support kế hoạch (Normal 1.233.791, DoS 4.606, Port Scanning 118 trong train) nhưng được báo riêng theo quyết định người dùng.

### E2 · phân loại dạng tấn công, oracle

Đủ **40/40** lượt: hai dataset × năm seed × bốn cấu hình. Macro-F1 test mean ± SD của TabNet+k-Means SMOTE là **0,5882 ± 0,0721** trên NSL và **0,6676 ± 0,0418** trên CICIDS; LightGBM attack-only lần lượt **0,7000** và **0,9815**. NSL U2R support 67: recall mean **56,72%** với TabNet+k-Means SMOTE, **46,27%** với LightGBM. CICIDS Infiltration support 11: các mean recall đều cao nhưng precision/F1 biến động mạnh do support nhỏ. Ghi rõ fallback SMOTE thực tế theo seed/lớp.

### E3 · toàn hệ hai tầng

Đủ **40** báo cáo cấu hình/dataset/seed. Ở NSL, macro-F1 test mean của hai tầng là **0,6188** (TabNet) và **0,6753** (LightGBM attack-only), thấp hơn LightGBM một tầng **0,7106**. Ở CICIDS, lần lượt **0,5283** và **0,6000**, so với LightGBM một tầng **0,6447**. Gate hai tầng có FPR test NSL **8,444%** và CICIDS **1,028%** theo các split tương ứng. Ngưỡng chọn trên validation; không ép lại test về 1%.

### E4 · tải review và lỗi lớp hiếm

Cutoff được fit trên validation và chỉ gắn cờ, không xóa alert. Ở mức mục tiêu review 10%, CICIDS gắn cờ **10,27%** alert test, thu hồi **57,69%** báo giả với precision báo giả **57,05%**. NSL phải xem lại **29,52%** alert để thu hồi **38,00%** báo giả; precision báo giả **9,62%**, gần mức nền 7,20%. Chưa có mức tải chung/SLA được chấp nhận cho nguồn mới.

### E5–E6 · XAI

E5 full census giải thích đủ **11.392/11.392** cảnh báo NSL ở từng seed 42–46 (56.960 tổng) và **129.023/129.023** cảnh báo CICIDS qua 5 seed bằng TreeSHAP, TabNet masks và LIME tầng 2. Trên NSL, end-to-end macro-F1 (gate + TabNet trên toàn test) là **0,6167 ± 0,0541 SD**; p50 LIME R² trung bình qua seed là **0,2414 ± 0,2174 SD**, min–max **0,0348–0,5376**. Recall/F1 end-to-end thấp nhất ở R2L (**0,2408 ± 0,1007 / 0,3297 ± 0,1161**, support 2.885) và U2R (**0,3970 ± 0,1135 / 0,2958 ± 0,1699**, support 67); gate bỏ sót trung bình 1.765 R2L và 19 U2R mỗi seed. [Bảng E5 full NSL](e5-nsl-full-multiseed.md). CICIDS end-to-end macro-F1 **0,5406 ± 0,0356 SD**, LIME p50 R² **0,2060 ± 0,0450 SD**; precision/F1 end-to-end Web Attack (**support 41, F1 0,1227 ± 0,0985**) và Infiltration (**support 11, F1 0,0503 ± 0,0302**) rất thấp. [Bảng E5 full CICIDS](e5-cicids-full-multiseed.md). Bổ sung TreeSHAP Stage 1 trên toàn bộ alert qua gate của 5 seed: NSL **11.392/seed** (FPR/FNR test 8,444%/17,619%; additivity max `4,17e-14`), CICIDS mean **25.804,6/seed** (1,0281%/0,00776%; `9,06e-14`), SIMARGL public-LABEL mean **38.190,6/seed** (0,8707%/0,00341%; `6,31e-14`). [Bảng NSL/CICIDS](e5-stage1-multiseed.md) · [bảng SIMARGL](e5-simargl-public.md). Các census Stage 1 dùng test split E1 đã dùng; SIMARGL còn có curation nhãn toàn archive trước split. Không bao gồm mẫu gate bỏ sót và không phải xác nhận độc lập mới. E6 Stage 2 trên neighbor thật (150 NSL, 191 CICIDS; năm model seed) cho MAE LIME chuẩn **0,376 / 0,452** so với baseline hằng **0,336 / 0,132**; grouped LIME NSL là **0,352 / 0,336**. E6 Stage 1 bổ sung cho MAE **0,2436 ± 0,0000** so với **0,4002 ± 0,0000** trên NSL, nhưng **0,6304 ± 0,0050** so với **0,2123 ± 0,0027** trên CICIDS; Jaccard top-5 LIME/TreeSHAP **0,258 / 0,273**. Đây là kiểm độ trung thành cục bộ trên mẫu phân tầng, không đo chất lượng phát hiện hoặc quan hệ nhân quả. [Chi tiết E6 và theo nhãn](e6-real-neighbors.md).

Global TreeSHAP/masks chạy trên toàn bộ test seed 42: NSL **22.544 dòng**, 11.392 qua gate, sai số additivity tối đa `4,18e-14`; CICIDS **277.776 dòng**, 25.827 qua gate, `8,53e-14`. TabNet masks được tổng hợp theo lớp thật và lớp dự đoán; lớp support thấp (U2R 67, Infiltration 11) có thứ hạng bất định. Interventional TreeSHAP được loại khỏi cấu hình mới sau khi sai lệch 0,186 raw-margin ở một mẫu NSL ngoại lệ; path-dependent TreeSHAP dùng cover từ train và vượt kiểm cộng toàn split.

RQ5 được nối thêm với top-5 của Tables 10–12 bài XAI-IDS (2024) qua tên đặc trưng: overlap `3/5` ở ba lớp SIMARGL, `1–4/5` theo lớp CICIDS, và `0–3/5` theo lớp NSL. Đây chỉ là đối chiếu mô tả; captions bài gốc không khóa model/aggregation, còn XAI local là binary-gate SHAP hoặc TabNet masks với subset khác. [Bảng từng lớp và hash nguồn](rq5-feature-reference.md).

Trên demo 4 dòng, trước đây đo median khoảng **3,3–3,6 giây** tới quyết định và thêm **1,6–1,7 giây** để giải thích. Hiện Core có detached Docker worker tùy chọn, receipt đủ phase/lỗi/hủy và lệnh status/stop. Benchmark kiểm soát 400 dòng demo lặp, 200 alert, 1 CPU/3 GiB, 5 lần mỗi chế độ: detect-only median **5,81 giây** khi rảnh và **6,80 giây** khi XAI đang chạy (tỷ lệ **1,17×**); async trả quyết định trong **5,12 giây**, lệnh sync hoàn tất report trong **29,70 giây**. Cả năm lượt detect đồng thời bắt đầu/kết thúc lúc receipt worker còn running; mọi quyết định khớp giữa bốn chế độ. Worker giải thích 150 alert và hoàn tất 47,48 giây sau detections-ready. Đây là tải hệ thống trên dữ liệu demo lặp, không phải SLA hay throughput traffic độc lập; xem [benchmark và runbook](core-async-xai.md).

## Core và tái lập local

Đã train seed 42 từ đầu cho Core NSL-KDD và CICIDS-2017. Trên test, NSL macro-F1 hai tầng **0,62549**; CICIDS **0,55167**. Kết quả CICIDS là một lượt xác nhận Core theo split dòng, không cộng vào 35 lượt E1. Runtime Docker CPU và lệnh chạy ở [local-runtime.md](local-runtime.md); metrics, hash bundle/đầu vào, timing và global reports ở [core-local-cpu.md](results/core-local-cpu.md). Source/archive, model bundles, raw CSV và row-level outputs ở ngoài Git.

E2 downstream nay kiểm receipt v2 và hash trước khi nạp model. `--retry-incomplete` chỉ di chuyển job chưa có receipt hoàn tất sau khi manifest khớp, giữ log/checkpoint cũ và bắt đầu lại cùng seed/ngân sách. Full suite hiện tại: **219 passed** trong 44,05 giây; bốn warning đến từ SciPy/TabNet, không có test fail.

## Trạng thái nghiệm thu

| Hạng mục | Trạng thái |
|---|---|
| P0 | Chưa tái lập được log từng seed/checkpoint và provenance đủ để xác minh kết quả bàn giao. |
| E1 | **105/105 lượt ma trận đã chạy** trên NSL, CICIDS2017 và SIMARGL2021 public-LABEL theo scope người dùng chốt. Kiểm chuyển capture SIMARGL đủ lớp vẫn thiếu; SIMARGL2022 báo riêng. |
| E2–E4 | Có ma trận NSL/CICIDS nhiều seed; chưa chứng minh chuyển capture/nguồn. |
| E5–E6 | E5 full census đủ 5 seed trên NSL/CICIDS; TreeSHAP Stage 1 census toàn bộ alert qua gate 5 seed cả ba nguồn. E6 Stage 2 real-neighbor có 150 NSL/191 CICIDS anchor và 5 model seed. E6 Stage 1 đã chạy trên NSL/CICIDS và SIMARGL public-LABEL; lợi thế LIME lần lượt trái chiều theo dataset và âm trên SIMARGL (90 anchor, 5 seed). Chưa có Stage 2 SIMARGL hoặc đủ mọi explainer/tầng; không có capture độc lập. |
| Core | Đã chạy local trên NSL/CICIDS, chưa có SIMARGL raw hoặc live, chưa có SLA. |
| P8 | Có đủ bằng chứng để viết kết quả có cả thuận lợi và bất lợi; chưa có bản luận văn/báo cáo nghiệm thu được phê duyệt. |

Xem [checklist nghiệm thu](acceptance-checklist.md), [theo dõi tiến độ](project-status.md), [đối chiếu yêu cầu tài liệu bàn giao](local-research-checklist.md). Các kết quả tại đây không được dùng để tuyên bố hoàn tất đề án khi các mục mở còn lại chưa được giải quyết hoặc ghi nhận là giới hạn được nghiệm thu.
