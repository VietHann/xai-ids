# Báo cáo kết quả nghiên cứu XAI-IDS

**Ngày chốt bằng chứng: 15/12/2026.** Đây là báo cáo tổng hợp từ các lần chạy và artifact đã kiểm trong repository. Báo cáo kết luận trong đúng phạm vi dữ liệu/split được chạy; không xem đây là nghiệm thu chính thức hay bằng chứng triển khai production.

## Tóm tắt

Repository có một pipeline IDS hai tầng chạy được trên CPU local cho NSL-KDD và CICIDS-2017, có cấu hình SIMARGL2021 public-LABEL cho Stage 1, báo cáo JSON/HTML và XAI tùy chọn. E1 nhị phân hoàn tất 105/105 lượt trong mẫu số chính và có thêm 35/35 lượt SIMARGL2022 v1 `ALERT` theo capture-day được báo riêng; P0 baseline đa lớp rerun hiện tại cũng hoàn tất 105/105 receipt-verified lượt (7 model × 5 seed × 3 bộ). Holdout SIMARGL2022 chỉ có 14 Port Scanning test và không có DoS ở validation/test. Các thí nghiệm cho thấy ngưỡng FPR 1% trên validation không bảo đảm mức tương tự trên test hoặc nguồn/capture khác. E2/E3 không chứng minh kiến trúc hai tầng hoặc k-Means SMOTE tốt hơn một baseline LightGBM một tầng trong toàn cục. E5 giải thích toàn bộ alert Stage 2 của NSL/CICIDS trong các split đã dùng; E6 cho kết quả fidelity trái chiều, phần lớn không vượt baseline đơn giản. Vì vậy kết luận phù hợp là **pipeline và phần lớn thí nghiệm nội bộ đã được triển khai, nhưng hiệu quả tổng quát hóa và chất lượng giải thích chưa được chứng minh đủ để nghiệm thu toàn đề án**.

## Trả lời câu hỏi nghiên cứu

| Câu hỏi | Bằng chứng hiện có | Kết luận trong phạm vi đã đo |
|---|---|---|
| **RQ1. Hai tầng có giảm bỏ sót tấn công hiếm so với mô hình một tầng không?** | E3 so sánh trên cùng split/seed: macro-F1 hai tầng + TabNet là **0,6188 NSL** và **0,5283 CICIDS**; hai tầng + LightGBM attack-only là **0,6753** và **0,6000**. LightGBM một tầng đạt **0,7106** và **0,6447**. Gate giữ FNR test NSL **17,619%**; lỗi gate không thể được Stage 2 khôi phục. | **Chưa chứng minh được lợi ích tổng thể của hai tầng.** Một số recall lớp hiếm có thể cao ở Stage 2 oracle, nhưng mẫu bị gate bỏ sót và support nhỏ làm hạn chế kết luận end-to-end. Không tuyên bố hai tầng vượt trội. |
| **RQ2. k-Means SMOTE có cải thiện TabNet so với không resample/SMOTE không?** | E2: TabNet+k-Means macro-F1 là **0,5882 ± 0,0721 NSL** và **0,6676 ± 0,0418 CICIDS**; TabNet+SMOTE CICIDS đạt **0,7410 ± 0,0780**. NSL U2R recall tăng lên **56,72%** với k-Means SMOTE so với 34,33% không resample, nhưng support test chỉ 67. LightGBM attack-only đạt macro-F1 **0,7000 NSL / 0,9815 CICIDS**. | **Không có cải thiện ổn định trên toàn bộ lớp/bộ dữ liệu.** Có tín hiệu trên một lớp hiếm NSL, nhưng kết quả tổng thể và cấu hình CICIDS không ủng hộ việc chọn k-Means SMOTE như phương án thắng chung. |
| **RQ3. Mọi alert có được giải thích đủ nhanh để analyst dùng không?** | E5 census Stage 2: **56.960** alert NSL và **129.023** alert CICIDS qua 5 seed, có TreeSHAP, TabNet masks và LIME. KernelSHAP TabNet bổ sung full census cùng các gate: **56.960 NSL + 129.023 CICIDS**, 256 masks/alert, seed 42; p50 mỗi lời giải thích **73,5–79,2 ms**, p95 **112,2–119,4 ms** trên T4. Đây là thời gian gọi KernelSHAP, không phải latency đầu-cuối của Core/SOC. TreeSHAP Stage 1 chạy census alert qua gate trên cả ba nguồn E1; **Stage 1 LIME full-alert chưa có receipt**, nên chưa thể nói mọi alert có đủ bundle như thiết kế. Core có JSON/HTML, review flag và XAI nền; benchmark CPU demo lặp đo detect-only chậm khoảng **17%** khi XAI đồng thời. Core SIMARGL trên 249.293 feature rows đạt 0,374/0,419 giây p50/p95 cho transform+score; full CLI cap TreeSHAP 2 hàng mất 8,03 giây (~31 nghìn rows/s), không phải SLA. | **Đã chứng minh khả năng tạo explanation offline trong phạm vi đo**, chưa chứng minh “đủ nhanh cho SOC/production”. SIMARGL chỉ định dùng cho Stage 1 và giải thích cảnh báo theo thiết kế gốc; các phép benchmark không phải lưu lượng live hoặc SLA thực tế. |
| **RQ4. SHAP, LIME và masks faithful, ổn định và đồng thuận đến đâu?** | KernelSHAP TabNet có full census theo từng seed và predicted class; stability budget/seed vẫn chỉ trên mẫu phân tầng. TreeSHAP vượt kiểm additivity trên tập đã đo. E6 real-neighbor Stage 1: LIME vượt baseline hằng ở NSL (**MAE 0,2436 vs 0,4002**) nhưng kém ở CICIDS (**0,6304 vs 0,2123**) và SIMARGL (**0,449 vs 0,097**). E6 Stage 2 LIME chuẩn kém baseline aggregate ở NSL/CICIDS. Dependency-block donor diagnostic trên CICIDS có paired score-change delta trung bình **+0,039 TreeSHAP / +0,019 masks / +0,019 LIME** trong hybrid qua ngưỡng hỗ trợ cục bộ P95. | **Chưa có phương pháp nào được chứng minh đáng tin cậy đồng đều.** Additivity chỉ xác nhận phép cộng attribution, không xác nhận fidelity hoặc nguyên nhân. Diagnostic mới loại khoảng 9–11% hybrid theo proxy P95 và tỷ lệ loại không tốt hơn random nhất quán; nó vẫn tạo hybrid, không kiểm ràng buộc protocol/flow, và dùng split đã xem. Chưa có perturbation được chứng minh bảo toàn cấu trúc mạng. |
| **RQ5. Đặc trưng nổi bật có khớp Tables 10–12 của XAI-IDS (2024) không?** | So tên top-5 cho thấy overlap **3/5** ở ba lớp SIMARGL, **1–4/5** theo lớp CICIDS và **0–3/5** theo lớp NSL. | **Chỉ có đối chiếu mô tả, chưa tái lập trực tiếp bảng bài báo.** Bài gốc không khóa rõ model/aggregation; repo đang so các phương pháp, mục tiêu và tập mẫu khác nhau. Không kết luận tương đồng phương pháp luận từ overlap tên. |

## Kết quả hệ thống và benchmark

### Stage 1 và chuyển nguồn

E1 hoàn tất **105/105 lượt** (7 mô hình × 5 seed × NSL-KDD, CICIDS-2017, SIMARGL2021 public v1). Trên NSL, mọi mô hình có FPR test cao hơn 1%; LightGBM seed summary có FPR **8,44%** và FNR **17,62%**. Trên CICIDS chia theo dòng, **13/35** lượt vượt 1% FPR test dù tất cả đạt mục tiêu validation; LightGBM trung bình FPR **1,0281%**, FNR **0,0078%**. Kết quả này cho thấy ràng buộc validation không chuyển nguyên vẹn sang test.

SIMARGL E1 dùng public v1 `LABEL` theo quyết định giữ SIMARGL2021 trong mẫu số; SIMARGL2022 `ALERT` được báo riêng. SIMARGL2021 random-vector split cho LightGBM FPR **0,8707%**, FNR **0,0034%**, nhưng strict temporal holdout chỉ có 39 vector Attack mới, toàn Port Scanning; LightGBM bỏ sót 30/39. SIMARGL2022 có thêm 35 lượt trên holdout ngày 20/03: KNN, LightGBM và Random Forest bắt được cả 14 Port Scanning, với FPR **0,098%**, **1,378%** và **1,431%**; KNN mất khoảng **627 giây** để chấm test. Holdout này không có DoS ở validation/test và chỉ có một ngày test, nên không chứng minh chuyển capture đủ lớp/ổn định. Xem [báo cáo E1 SIMARGL2022](simargl2022-e1-capture-day.md).

### P0 baseline đa lớp rerun hiện tại

Ma trận mới hoàn tất 105/105 lượt với 7 model × seed 42–46 × NSL-KDD, CICIDS-2017 và SIMARGL2021 public v1. Đây là protocol `p0-multiclass-current-prepared-v2` trên prepared splits, không phải khôi phục kết quả P0 lịch sử. Test macro-F1 tốt nhất theo dataset lần lượt là DNN **0,6041 ± 0,0148**, LightGBM **0,8929 ± 0,0110**, và KNN **0,9553 ± 0,0000**; các model được nêu chỉ là cao nhất trong ma trận đã chạy, không phải lựa chọn triển khai. Kết quả lớp hiếm còn yếu: NSL U2R support 67 có recall từ 0 đến 0,4716; CICIDS Infiltration support 11 và Web Attack support 41; SIMARGL Port Scanning support 299 có recall từ 0 đến 0,9398 tùy model. [Báo cáo P0 rerun](p0-current-rerun.md) liên kết bảng metric mean/per-seed/per-class, confusion matrices từng seed và figure tổng hợp.

### Stage 2 và end-to-end

E2 có 40 lượt (5 seed × 4 cấu hình × NSL/CICIDS). Kết quả oracle của LightGBM attack-only cao hơn TabNet trong macro-F1 trên cả hai bộ. TabNet resampling có thay đổi theo lớp/seed và fallback được ghi lại; recall cao ở Infiltration CICIDS đi cùng support chỉ 11 mẫu.

E3 có 40 báo cáo cấu hình/dataset/seed. LightGBM một tầng có macro-F1 cao nhất trong các đối chứng nêu ở đây; hai tầng vẫn hữu ích để tách quyết định phát hiện và gán loại, nhưng chưa có bằng chứng rằng cấu trúc này tăng hiệu năng tổng thể. CICIDS E2/E3 chia theo dòng, không phải giữ ngày/capture. Kết quả theo ngân sách và mặc định được báo riêng, không chọn ngưỡng trên test.

### XAI và hiệu năng

E5 đã tạo explanation census trong phạm vi nêu ở RQ3, nhưng chưa đủ Stage 1 LIME full-alert để đáp ứng bundle mỗi alert trong đề cương. KernelSHAP TabNet hiện cũng có full census ở cấu hình 256 masks/seed 42 trên toàn bộ alert theo từng gate; thứ hạng được tách theo seed và predicted class, với support và receipt trong [báo cáo/artifacts](e5-kernelshap-census.md). Chất lượng surrogate LIME Stage 2 trên alert toàn tập còn yếu và biến động: p50 R² trung bình seed **0,2414 ± 0,2174 NSL** và **0,2060 ± 0,0450 CICIDS**. Những chỉ số này không thay thế fidelity trên dữ liệu thật. TabNet masks là trọng số chú ý không dấu, không phải đóng góp nhân quả.

Core chạy từ dữ liệu nguồn cho NSL/CICIDS, đóng gói transform/model/metadata, nhận CSV đặc trưng và xuất JSON/HTML. Core Stage 1 riêng cho SIMARGL2021 public-LABEL cũng đã train/package/detect và chạy TreeSHAP; strict test chỉ có 39 Attack mới, không có DoS. Chưa nhận sensor `ALERT` trong Core, PCAP hay lưu lượng live. XAI worker nền đã kiểm parity quyết định và trạng thái job; latency demo không phải SLA. Resume hiện ở ranh giới stage, chưa khôi phục giữa epoch TabNet.

## Chất lượng bằng chứng và giới hạn

- **P0 lịch sử chưa được xác minh; P0 hiện tại đã rerun.** Không tìm thấy logs per-seed, split receipts hoặc provenance đủ cho kết quả bàn giao. Notebook Random Forest có leakage trước split và output không nhất quán. Ma trận mới 7 × 5 × 3 có receipt/hash 105/105, nhưng dùng current prepared splits và protocol mới; nó không làm cho số lịch sử trở thành có thể tái lập. Xem [audit P0](p0-evidence-audit.md) và [báo cáo rerun](p0-current-rerun.md).
- Không có capture độc lập mới được kiểm đủ cả Normal và Attack để xác nhận tổng quát hóa. Các split theo dòng và capture đã dùng không thay thế tập xác nhận chưa xem.
- E6 hiện có real-neighbor fidelity và donor replacement stress test. Chẩn đoán dependency-block mở rộng trên CICIDS có 15 lượt, 5 model seed × 3 LIME seed; paired score-change delta trung bình top-ranked trừ random là **+0,039 TreeSHAP / +0,019 masks / +0,019 LIME** trong phần hybrid qua support filter. Khoảng 9–11% hybrid vượt P95 proxy và support rate không tốt hơn random nhất quán. Cả phép đo cũ lẫn mới đều không xác nhận flow hợp lệ hoặc ràng buộc liên trường; kết quả mới chỉ là sensitivity diagnostic trên split đã dùng. Chưa có deletion/perturbation bảo toàn đầy đủ ràng buộc flow. Chưa có đánh giá chuyên gia SOC; [protocol/packet mù 13 case](e6-soc-review-protocol.md) và hai phiếu độc lập đã chuẩn bị, chưa có rating. Stage 2 SIMARGL nằm ngoài thiết kế gốc, nơi SIMARGL chỉ dùng cho Stage 1 và alert explanations.
- Chưa có tích hợp live, throughput trên traffic thực, hoặc SLA nghiệm thu.
- SIMARGL public-LABEL có curation dựa trên nhãn toàn archive trước split; metric unweighted trên vector duy nhất. Không gộp kết quả này với sensor SIMARGL2022 `ALERT`.
- Test phần mềm là bằng chứng của code, không phải chất lượng mô hình. Full suite trước E6 đạt 238 passed; sau report generator đạt 252 passed ([receipt](results/test-suite-20261215-kernelshap.md)); sau Core SIMARGL đạt 261 passed; sau bổ sung runner E5 Stage 1 LIME đạt **265 passed, 5 warnings trong 42,09 giây** ([receipt mới nhất](results/test-suite-20261216-e5-stage1-lime-resume.md)). Đây là kiểm code, không phải metric nghiên cứu; kết quả nghiên cứu phải được đọc từ bảng/receipt tương ứng.

## Kết luận và điều kiện nghiệm thu

> Kết quả hiện tại xác nhận một prototype nghiên cứu hai tầng có XAI chạy được và có thí nghiệm nhiều seed trên các split được định nghĩa. Nó **không** xác nhận hai tầng tốt hơn mô hình một tầng, không xác nhận ngưỡng FPR/FNR chuyển tốt sang ngày/capture khác, và không chứng minh explanation là nguyên nhân hoặc đủ tin cậy cho analyst. Bằng chứng mạnh nhất hiện có là khả năng tái lập pipeline nội bộ, kết quả benchmark đã lưu receipt, và một số phép kiểm XAI có giới hạn rõ.

Để nâng thành bộ hồ sơ nghiệm thu, cần: (1) giữ rõ P0 cũ là không thể xác minh, dù baseline hiện tại đã rerun; (2) có capture độc lập, đủ Normal và Attack, với nhãn/provenance đã xác minh; (3) khóa phép đo E6 bảo toàn cấu trúc và đánh giá analyst/SOC; (4) chạy performance trên workload thực và xác định SLA cùng bên nghiệm thu. Các điểm này là điều kiện bằng chứng bên ngoài; không được đánh dấu đạt bằng cách chạy lại trên test đã xem hoặc diễn đạt mạnh hơn kết quả.

## Tài liệu và artifact chi tiết

- [Tổng hợp số liệu đầy đủ theo E1–E6](research-results-synthesis.md)
- [Checklist nghiệm thu và thứ tự việc còn lại](acceptance-checklist.md)
- [E1 SIMARGL2021 public-LABEL và giới hạn](simargl-public-e1-full.md)
- [E2 oracle](e2-matched-results.md) · [E3 end-to-end](e3-matched-results.md) · [E4 review](e4-review-flag.md)
- [E5 explanation census](e5-alert-explanations.md) · [E6 real-neighbor](e6-real-neighbors.md)
- [E6 dependency-block diagnostic](e6-dependency-block-perturbation.md) · [15 run receipts and manifest](results/e6-dependency-block-cicids/manifest.json)
- [P0 artifact audit](p0-evidence-audit.md) · [P0 current rerun](p0-current-rerun.md) · [Core local benchmark](results/core-local-cpu.md) · [Core SIMARGL](core-simargl-reproduce.md)
