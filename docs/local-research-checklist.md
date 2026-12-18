# Rà soát nghiệm thu XAI-IDS trên máy local

Tài liệu bàn giao gốc được kiểm tra ngày 14/12/2026; checklist cập nhật đến 19/12/2026. Mốc code ban đầu lúc đối chiếu là `a985ad2`; trạng thái cập nhật tiếp theo được ghi trong [completion audit](completion-audit.md), [handoff](HANDOFF.md) và checklist nghiệm thu. Suite 18/12 đạt 387 passed, 0 skipped, 4 warnings sau khi bổ sung adapter và portability SIMARGL2022 Core ([receipt](results/test-suite-20261218-simargl2022-core.md)); full suite mới nhất ngày 19/12 đạt 399 passed, 0 skipped, 5 warnings ([receipt](results/test-suite-20261219-iot23-det-label.md)). Bản bàn giao capture-day mới kèm audit CICIDS 140/140 và 140 receipts; snapshot partial 58/140 được giữ trong phần lịch sử. E6 IoT-23 `CTU-IoT-Malware-Capture-48-1`, `CTU-IoT-Malware-Capture-7-1` (Mirai), `CTU-IoT-Malware-Capture-60-1` (Gafgyt) và Capture 34-1 đều thiếu support lớp theo protocol đã khóa ([Capture 48](results/e6-iot23-capture48-preflight-20261218.md), [Capture 7](results/e6-iot23-capture7-preflight-20261218.md), [Capture 60](results/e6-iot23-capture60-preflight-20261218.md)). Capture 34-1 dừng ở 12 Normal/1.633 Attack; Capture 60 dừng ở 0 Normal/51 Attack. Cả hai đều dừng trước packet extraction hay model score.
Nguồn bàn giao là thư mục `X-IDS/` tại commit
`52fd86f439347521724f0c74c802fbe034728667` của repo bàn giao. Năm tệp gốc
được lưu nguyên byte tại `docs/handoff-original/` trên máy này. Repo bàn
giao có quyền truy cập riêng, repo chính công khai. Năm tài liệu gốc trong
`docs/handoff-original/` được theo dõi trong Git và giữ nguyên byte/hash; không
đưa dữ liệu raw, checkpoint hay output từng flow vào repo.

Inventory tên và loại tệp trong `.local/data` ngày 16/12/2026 chỉ thấy NSL-KDD
(2 tệp nguồn) và CICIDS-2017 (8 CSV cùng manifest); không thấy capture mới hay
archive SIMARGL riêng chưa dùng ở đó. `.local/runs/` có các cache và kết quả
SIMARGL đã dùng trong những phép đo đã báo cáo, không phải holdout mới. Việc
kiểm tra này không quét các thư mục ngoài repo và `.local/`, cũng không đọc
nội dung tệp raw.

Đã kiểm tra trực tiếp danh sách thư mục Drive bàn giao ngày 14/12/2026; có
đúng năm tài liệu nêu trên (`Tai_Lieu_Ban_Giao_XAI_NIDS.docx`,
`ThachTuanCuong_Decuong.pdf`, `TWO_STAGE_PLAN.md`, `XAI-IDS.pdf`,
`XI2S-IDS.pdf`). Không thấy log P0 từng seed, bảng kết quả chi tiết, archive
sensor hay checkpoint. Repo Git bàn giao cũng không chứa các artifact đó.

## Phạm vi theo tài liệu gốc

- Đề cương, trang PDF 7–10, đặt phạm vi ba bộ dữ liệu, LightGBM nhị phân,
  TabNet attack-only, k-Means SMOTE và XAI cục bộ/toàn cục. Yêu cầu XAI bất
  đồng bộ xuất hiện ở cuối chương 1. Giải trình trang PDF 13 bỏ tích hợp LLM
  để tạo báo cáo, đây là bản điều chỉnh được áp dụng cho chương 3.
- Tài liệu bàn giao 08/12 ghi P0 hoàn thành và chỉ cung cấp trung bình,
  P1–P3 đã gộp, P4–P6 chưa bắt đầu ở thời điểm đó. Bảng P0 thiếu dữ liệu
  từng seed, độ lệch chuẩn và manifest split, kể cả trong cây Git bàn giao.
- TWO_STAGE_PLAN, mục 3–8, định nghĩa RQ1–RQ5, ngân sách FPR validation,
  năm seed, đối chứng oracle và toàn hệ, giải thích theo cảnh báo, thời gian
  và đối chiếu đặc trưng. NSL-KDD và CICIDS nhóm 7 nhãn là hai bộ chính cho
  TabNet. SIMARGL ưu tiên E1 và XAI tầng 1; 15 nhãn CICIDS/UNSW là tùy chọn.
- XAI-IDS 2024 dùng bảy baseline và SHAP/LIME với ba benchmark, so bộ thuộc
  tính chọn trước với toàn bộ. Bảng 1–3 giải nghĩa đặc trưng, bảng 5 định
  danh phạm vi dữ liệu, bảng 6–9 mô tả hiệu năng, bảng 10–12 là top-5 đặc
  trưng theo lớp, bảng 14–15 đo thời gian trên cấu hình khác.
- XI2S-IDS 2025 dùng LightGBM, bộ phân loại BiLSTM attack-only và SMOTE,
  trên CICIDS2017 chi tiết và UNSW-NB15. Bảng 4–5 mô tả cổng, bảng 6–7 mô
  tả hệ thống, bảng 10–11 mô tả FNR lớp hiếm trên taxonomy của bài báo.
  Các con số tham khảo không được dùng làm kết quả của repo hoặc làm đích
  tuning. Bài báo để thử nghiệm thực địa cho công việc tiếp theo.

## Checklist đối chiếu

| Mục | Hiện trạng và điều kiện đóng |
|---|---|
| P0 | **Rerun hiện tại hoàn tất; artifact lịch sử chưa xác minh.** [Báo cáo P0 đa lớp](p0-current-rerun.md) ghi 70/70 run NSL/CICIDS được giữ và 35/35 SIMARGL grouped-vector run mới có receipt/hash; SIMARGL P0 cũ bị thay khỏi kết luận sau audit chọn mẫu theo nhãn archive-wide. [Audit nhánh gốc và notebook](p0-evidence-audit.md) ghi rõ log lịch sử thiếu và vấn đề notebook; không thay bảng lịch sử bằng số rerun. Rerun dùng prepared random splits và không chứng minh capture holdout. |
| P1 | **Code đã kiểm trong Core.** Runner dùng metadata, FPR/FNR và val riêng. Kiểm hồi quy với baseline P0 lịch sử phụ thuộc log gốc. |
| P2 | **Có bằng chứng.** Wrapper TabNet, attack-only, fallback theo lớp, E2 40 lượt. Capped oversampling NSL nay tra ID từ tên R2L/U2R; test đổi thứ tự lớp xác nhận cap vẫn gắn đúng lớp. SHAP CLI và plot mặc định chọn lớp tấn công đầu tiên theo metadata; class index được kiểm tra phạm vi. Cần ghi lựa chọn siêu tham số từ validation và hạn chế one-hot phân số ở dữ liệu nội suy. |
| P3 | **Có bằng chứng.** Tách train theo tiến trình, cổng và kết hợp có test. CLI Core NSL/CICIDS sinh JSON/HTML, đã kiểm bundle di chuyển. |
| P4 / E1 | **105/105 lượt trong mẫu số chính; thêm 35/35 SIMARGL2022 và strict-forward SIMARGL2021 báo riêng.** Ba ma trận chính dùng NSL, CICIDS và SIMARGL2021 public v1 `LABEL`; [kết quả chính, hash, support theo lớp](simargl-public-grouped-vector.md). SIMARGL grouped-vector giữ nhãn xung đột cùng partition và không có hash overlap, nhưng split ngẫu nhiên theo vector chứ không theo capture. E1 SIMARGL trước đó có archive-wide label curation được giữ trong [báo cáo lịch sử](simargl-public-e1-full.md), không cộng vào mẫu số chính. SIMARGL2022 v1 `ALERT` chạy theo capture-day ([kết quả](simargl2022-e1-capture-day.md)); validation/test không có DoS và test chỉ có 14 Port Scanning. [Strict-forward result](simargl-public-e1-strict-forward.md) dùng parts 1–2 train, strict-new part 3 validation, strict-new part 4 test; có 30 lượt seeded trên sáu mô hình cùng một lượt KNN exact deterministic. KNN bỏ sót 39/39 vector Attack test. Strict test chỉ có 39 Port Scanning vector Attack mới. Chưa có capture độc lập đủ lớp. |
| P4 / E2 | **40 lượt có bảng tổng hợp.** Oracle trên tấn công thật, 5 seed × 4 cấu hình × 2 bộ. Giữ budget TabNet gần bằng nhau và báo fallback. Checkpoint gốc và dữ liệu từng dòng không nằm trong checkout. |
| P4 / E3 | **40 tổ hợp có kết quả.** 80 dòng val/test và 160 dòng replay hai chính sách. Split CICIDS theo dòng có vector đặc trưng lặp qua train/test. Bổ sung giữ ngày và chuyển nguồn cho tầng 1, không dùng hai phép này làm bằng chứng nhận dạng dạng tấn công tầng 2. |
| P4 / E4 | **Có bằng chứng theo split hiện tại.** Ngưỡng và tải review lấy từ validation, cờ đã vào Core. Thêm đồ thị theo lớp, phân tích drift và đo lại tải review khi có capture độc lập. |
| P5 / E5 | **Một phần; Stage 1 TreeSHAP đủ 5 seed cả ba nguồn; full census 5 seed NSL/CICIDS cho ba phương pháp và KernelSHAP.** [NSL](e5-nsl-full-multiseed.md): 11.392/11.392 alert mỗi seed bằng TreeSHAP, masks, LIME; LIME median R² seed-level p50 dao động 0,035–0,538. [CICIDS](e5-cicids-full-multiseed.md): 129.023/129.023 alert qua năm seed bằng ba phương pháp; end-to-end macro-F1 0,5406 ± 0,0356 và LIME p50 R² 0,2060 ± 0,0450. TreeSHAP census mọi alert qua gate cho 5 seed cả NSL/CICIDS ([bảng](e5-stage1-multiseed.md)) và SIMARGL public-LABEL ([bảng và giới hạn](e5-simargl-public.md)); Stage 1 LIME full census cũng đủ 5 seed trên ba nguồn, 382.190 alert (SIMARGL grouped-vector: 196.207) ([bảng/receipt](e5-stage1-lime-full-census.md)). Có [KernelSHAP TabNet full census](e5-kernelshap-census.md): 56.960 NSL + 129.023 CICIDS, 256 masks/seed 42, ranking theo predicted class và seed; max additivity error 7,77×10⁻¹⁶. Budget/explainer-seed stability vẫn trên mẫu phân tầng [NSL](nsl-stage2-kernelshap.md) (104 alert) và [CICIDS](cicids-stage2-kernelshap.md) (140 alert), Jaccard top-5 liên seed lần lượt 0,226–0,343 và 0,353–0,652. Global TreeSHAP/masks toàn test NSL/CIC seed 42 đã kiểm additivity. Còn chuẩn hóa fidelity đầy đủ giữa tầng/phương pháp và các nguồn. |
| P6 / E6 | **Đã chạy các chỉ số trong kế hoạch gốc, với giới hạn operational faithfulness; SIMARGL Stage 1 theo thiết kế.** Stage 2 trên NSL/CICIDS: 150/191 anchor, 5 model seed × 3 LIME seed; MAE đối chứng, agreement với masks, stability, latency, support và trùng vector. Chạy full trên Colab Tesla T4; donor stress test 8 donor/anchor cho paired delta top-5 trừ random lần lượt **0,1269** NSL grouped, **0,1779** NSL standard, **0,0419** CICIDS. Stage 1: LIME P(Attack) chấm trên 24 validation vector thật; TreeSHAP additivity, top-5 Jaccard, stability, latency, per-class. LIME MAE/baseline hiện hành là NSL **0,244/0,400**, CICIDS **0,630/0,212**, SIMARGL grouped-vector **0,640/0,075**. SIMARGL có 90 anchor, 5 seed; từng refit khớp receipt E1. Xem [kết quả SIMARGL grouped-vector](e6-simargl-grouped-vector-stage1.md). Bổ sung [controlled PCAP testbench](e6-controlled-packet-testbench.md): 260 flow tổng hợp, 60 biến thể, pipeline CICFlowMeter→LightGBM chạy; không tính TreeSHAP/XAI trên flow tổng hợp; classifier score bất biến nên đây chỉ là pipeline check, không phải E6 faithfulness evidence. Donor test không xác nhận attribution/nhân quả; phép ghép có thể vi phạm ràng buộc flow. So sánh tên top-5 với bảng 10–12 nay đã xuất, nhưng không tái lập trực tiếp vì bảng gốc không chỉ rõ model/gộp và local trộn mục tiêu/method. Bổ sung E6 feature-deletion trên anchor test thật: top-5 score-change vượt random controls ở cả ba nguồn Stage 1 và hai nguồn Stage 2 (5 seed). Đây là sensitivity, không phải operational faithfulness vì thay median/mode có thể tạo hybrid flow. Structural packet perturbation có nhãn đã xác minh vẫn là hướng kiểm chứng tăng độ mạnh, không được tuyên bố đã đạt bằng synthetic testbed hay hybrid feature rows. Kế hoạch gốc giới hạn SIMARGL ở Stage 1 và giải thích cảnh báo; Stage 2 không phải việc thiếu. |
| Core | **Đã chạy local, chưa nghiệm thu.** Docker CPU đã ghim dependency trực tiếp; launcher E1–E6, kiểm receipt E2, NSL và CICIDS train/inference đã chạy. CPU seed 42 được tái lập trên nguồn tại chỗ; demo mixed/clear qua JSON/HTML, bundle di chuyển và `train --resume` ở ranh giới stage đã kiểm. Async XAI có receipt lifecycle và kiểm success/failure/parity. Benchmark 5 lượt trên 400 dòng demo lặp: detect-only median 5,81 s lúc rảnh, 6,80 s khi XAI chạy; quyết định sẵn sàng sau 5,12 s trong khi lệnh sync hoàn tất sau 29,70 s. Chưa có SLA được nghiệm thu; đây không phải traffic độc lập. Core CLI resume ở ranh giới stage; E2 runner resume TabNet theo epoch. Xác nhận demo một seed không phải thêm 35 lượt E1/E2/E3 hay bằng chứng tổng quát hóa. |
| P7 | **Tùy chọn theo kế hoạch gốc.** CICIDS chi tiết và UNSW-NB15. |
| P8 | **Có báo cáo tổng hợp nghiên cứu và đầu ra bảng/hình tự sinh.** [Tổng hợp](research-results-synthesis.md), [handoff](HANDOFF.md); report mặc định kiểm cả E5 Stage 1 LIME receipts và phép transfer CICIDS improved, đồng thời xuất bảng/hình theo receipt E1–E6; với ba receipt E6 Stage 1 lượt mới sinh **21 CSV, 11 PNG và 1 SVG**. SIMARGL receipt kiểm source/split/seed/support/refit parity. Luận văn/báo cáo nghiệm thu chính thức và phê duyệt chuyên gia vẫn chưa có. |

## Câu hỏi nghiên cứu

| Câu hỏi | Bằng chứng và phần còn mở |
|---|---|
| RQ1 · FNR lớp hiếm của hai tầng | E3 đã có kết quả theo lớp và macro-F1. Cấu hình TabNet hai tầng thấp hơn LightGBM một tầng về macro-F1 trong hai chính sách đã đo. Báo riêng lỗi lọt cổng và lỗi sai loại, cùng support và độ lệch chuẩn. Cần đánh giá trên capture mới để bàn khả năng tổng quát. |
| RQ2 · k-Means SMOTE cho lớp hiếm | E2 cho thấy lợi ích tùy lớp/dataset. NSL U2R có 67 mẫu test, recall cải thiện với k-Means SMOTE trong nhóm TabNet, còn macro-F1 toàn bộ ưu tiên LightGBM attack-only. Nêu rõ fallback và kiểm tính hợp lệ của mẫu nội suy. |
| RQ3 · Giải thích kịp thời | E5 full NSL giải thích đủ mọi alert cho 5 seed; đo latency XAI và detect→XAI. Core có detached worker và receipt trạng thái; benchmark CPU 1 luồng trên 400 dòng demo lặp (200 alert) cho response async **5,12 s**, so với **29,70 s** tới report sync. Detect-only median **5,81 s** lúc rảnh và **6,80 s** với XAI đang chạy; quyết định khớp. E5 Stage 1 LIME census đo latency mean **56,06 ms NSL**, **27,41 ms CICIDS**, **20,17 ms SIMARGL grouped-vector**; R² mean qua seed **0,2590 / 0,1188 / 0,1854** ([bảng/receipt](e5-stage1-lime-full-census.md)). Stage 1 E6 LIME trên anchor thật mất **229,9 ± 5,0 ms/alert** NSL grouped và **84,5 ± 5,9 ms/alert** CICIDS; TreeSHAP **1,72 ± 0,04** và **1,97 ± 0,13 ms/alert**. Đây là benchmark dữ liệu demo lặp, không phải SLA hay traffic độc lập. |
| RQ4 · Faithfulness, agreement, stability | Stage 2 E6: 150 NSL/191 CICIDS anchor × 5 model × 3 LIME; MAE aggregate LIME cao hơn đối chứng hằng trên cả hai bộ. Donor stress test trên Colab T4 cho paired delta top-5 trừ random **0,1269 / 0,1779 / 0,0419** (NSL grouped/standard, CICIDS standard). Stage 1 E6 trên cùng mẫu: LIME lợi thế **+0,1566 ± 0,0000** NSL nhưng **−0,4181 ± 0,0067** CICIDS; SIMARGL grouped-vector **−0,5649 ± 0,0246** trên 90 anchor. TreeSHAP top-5 Jaccard **0,258/0,273/0,366**, Jaccard qua seed LIME **0,326/0,368/0,431**. Controlled PCAP testbench 260 flow/60 biến thể chạy pipeline, nhưng score giữ nguyên ở mọi biến thể; chỉ là kiểm thử pipeline, không chứng minh faithfulness. Cần perturbation giữ cấu trúc trên dữ liệu nguồn thật và explainer/tầng còn thiếu. E6 SIMARGL grouped-vector dùng split E1 đã dùng trước, không phải independent holdout; result JSON có một chuỗi `test_scope` lịch sử, được nêu rõ trong báo cáo mới. |
| RQ5 · Đặc trưng theo dạng tấn công | Global TreeSHAP/TabNet masks đã xuất theo lớp, kèm support/additivity; [KernelSHAP TabNet full census](e5-kernelshap-census.md) báo top-5 theo predicted class và model seed trên toàn bộ alert từng gate route. Stability theo budget/seed vẫn được đo trên mẫu phân tầng [NSL](nsl-stage2-kernelshap.md) và [CICIDS](cicids-stage2-kernelshap.md), mean top-5 Jaccard liên seed 0,226–0,343 và 0,353–0,652 tùy lớp. [Đối chiếu mô tả với Tables 10–12](rq5-feature-reference.md) đo overlap top-5 trên 15 lớp: SIMARGL 3/5 ở ba lớp; CICIDS 1–4/5 tùy lớp; NSL 0/5 ở DoS/R2L/U2R. Đây không phải replication vì bài gốc không khóa model/aggregation trong captions, local dùng gate SHAP, masks và các subset khác. E6 perturbation có ràng buộc và review chuyên gia vẫn mở. Support lớp hiếm làm ranking bất định. |

## Thứ tự triển khai

1. **Đã chuyển sang runtime CPU local** cho train/demo; seed, split, budget và hash nguồn được ghi trong runbook/results. Không dùng GitHub Actions.
2. **Đã siết receipt/hash** cho E2 downstream và Core stage resume; E2 TabNet có checkpoint/resume theo epoch với kiểm tra parity trong fixture CPU.
3. **Đã tách detection khỏi XAI tùy chọn** bằng detached worker; async success/failure, decision parity và năm lượt concurrent-load được kiểm. Detect-only chậm khoảng 17% dưới XAI CPU ở workload demo lặp; chưa có SLA.
4. **Đã xuất các bảng E1–E6 và so sánh RQ5 mô tả** từ artifact kiểm hash. Đã bổ sung chẩn đoán khoảng cách donor hybrid tới validation neighborhood; việc tiếp theo vẫn là perturbation XAI kiểm ràng buộc dữ liệu và đánh giá SOC, không gộp stress test thành bằng chứng nhân quả.
5. **Đã hoàn tất E1 SIMARGL trong mẫu số và phép bổ sung báo riêng:** SIMARGL2021 public-LABEL grouped-vector 35/35 lượt trong mẫu số chính ([báo cáo hiện hành](simargl-public-grouped-vector.md)); ma trận archive-wide curation trước đây được giữ lịch sử ([báo cáo cũ](simargl-public-e1-full.md)). SIMARGL2022 sensor ALERT 35/35 lượt theo capture-day được báo riêng ([báo cáo](simargl2022-e1-capture-day.md)). Phép bổ sung R-U-Dead-Yet→Slowloris đạt 5/5 seed, FNR 0% trên 19.785 vector DoS mới, FPR 1,27–1,43%; cùng archive, validation không có DoS, nên không tính mẫu số và không chứng minh capture/session generalization ([protocol/receipt](simargl-public-scenario-holdout.md)). Holdout strict-forward 2021 và 2022 vẫn thiếu DoS ở validation/test. Không tái sử dụng test đã xem để chọn cấu hình cho phép confirmatory mới.
