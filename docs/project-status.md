# XAI-IDS: một chỗ theo dõi công việc

`main` là mốc tiếp quản hiện tại. Xem [bàn giao cập nhật 14/12/2026](HANDOFF.md) để biết bằng chứng và giới hạn. Các nhánh lịch sử chỉ dùng để truy vết.

Đọc [bản tổng hợp kết quả hiện có](research-results-synthesis.md) trước; tài liệu ghi rõ kết quả chính và phần chưa đủ điều kiện nghiệm thu.

| Mốc | Bằng chứng và phần còn lại |
|---|---|
| P0–P3 | Mốc bàn giao gộp tới P3. Chưa kiểm chứng độc lập log P0 từng seed của bên bàn giao. |
| E1 | [35 lượt NSL](e1-nsl-full.md), [35 lượt CICIDS](e1-cic-uncapped.md) và [35 lượt SIMARGL2021 public-LABEL](simargl-public-e1-full.md): **105/105 lượt ma trận hoàn tất** (7 model × 5 seed × 3 nguồn). SIMARGL2022 v1 vẫn báo riêng. SIMARGL public strict holdout chỉ có 39 vector Attack mới, toàn Port Scanning; split ma trận là ngẫu nhiên theo vector và không thay kiểm chứng capture độc lập. |
| E2 | [40 lượt attack-only](e2-matched-results.md), hai bộ đầy đủ sau tiền xử lý; CICIDS chia theo dòng. |
| E3 | [40 đánh giá end-to-end](e3-matched-results.md) và [giao thức](e3-matched-fpr.md). Không gộp kết quả oracle Stage 2 với kết quả end-to-end. |
| E4 | [Ngưỡng FPR](p4-threshold-audit.md) và [giữ riêng ngày thu thập CICIDS](cicids-day-holdout.md) và [cờ xem lại với 5 seed](e4-review-flag.md). |
| E5–E6 | [E5 full NSL năm seed, 56.960 alert](e5-nsl-full-multiseed.md), [CICIDS năm seed, 129.023 alert](e5-cicids-full-multiseed.md); [TreeSHAP Stage 1 census 5 seed NSL/CICIDS](e5-stage1-multiseed.md) và [SIMARGL public-LABEL](e5-simargl-public.md). [E6 real-neighbor](e6-real-neighbors.md): Stage 2 có 150 NSL/191 CICIDS anchor × 5 model seed, full run trên Colab T4; donor stress test cho paired delta top-5 trừ random **0,1269 / 0,1779 / 0,0419** (NSL grouped/standard, CICIDS). Stage 1 LIME/TreeSHAP đo fidelity neighbor thật, agreement/additivity, stability và latency trên cả ba nguồn. LIME lợi thế Stage 1 **+0,1566 NSL**, **−0,4181 CICIDS**, **−0,3521 SIMARGL**; SIMARGL có 90 anchor, 5 seed và đúng E1 public-LABEL split. [RQ5 đối chiếu Tables 10–12](rq5-feature-reference.md) hiện có top-5 overlap mô tả theo 15 lớp, không phải replication. Chưa có Stage 2 SIMARGL, perturbation đủ ràng buộc hoặc capture độc lập. |
| Core | Có [runtime CPU local](local-runtime.md), [chuỗi E1–E6](local-runtime.md#chạy-các-giai-đoạn-e1e6-theo-thứ-tự), kiểm receipt E2 và launcher phục hồi job dang dở. Đã train mới từ dữ liệu nguồn, chạy CLI mixed/clear và global XAI trên toàn test split NSL/CICIDS seed 42; demo tái lập mixed (4 dòng, 2 alert/2 giải thích) và clear (2 dòng, 0 alert/0 Stage 2) từ bundle đã tách hardlink. Tùy chọn [XAI nền](core-async-xai.md) đã qua e2e success/failure, giữ parity quyết định và benchmark năm lượt tải đồng thời. Detect-only median 5,81 giây lúc rảnh, 6,80 giây khi XAI chạy. Full suite mới nhất: **224 passed**, 4 warning. [Biên bản CPU, additivity và đo detect→XAI](results/core-local-cpu.md). `train --resume` phục hồi ở ranh giới stage; không resume giữa epoch. Chưa có raw SIMARGL, live input hay SLA được nghiệm thu. |

[Ma trận đầy đủ và tiêu chí](experiment-plan.md). Không đồng nhất chạy thử với nghiệm thu.

[Checklist nghiệm thu](acceptance-checklist.md) · [Kịch bản demo NSL đã diễn tập](demo-nsl-runbook.md).

[Đối chiếu nguồn SIMARGL và ứng viên test độc lập](data-provenance-and-holdout.md).

[Kiểm tương thích CICIDS 2017→2018](cicids-cross-version-preflight.md): không dùng checkpoint 15 cột để chấm 2018. [Phép chuyển nguồn improved 7 đặc trưng](cicids-improved-transfer-full.md) đã chấm đủ 10 ngày, 63.195.145 dòng, FPR 0,0345%, FNR 97,0894%; không cần chạy lại để đóng mốc này.

## Kiểm chứng lịch sử và môi trường local

- Môi trường hiện tại dùng [Docker CPU trên máy local](local-runtime.md). Bốn workflow train/test/Kaggle cũ đã được gỡ khỏi cây mã nguồn.
- NSL-KDD: [tái lập CPU độc lập seed 42](results/core-nsl-hosted-cpu.md) và lượt local bổ sung trong [biên bản Core local](results/core-local-cpu.md); test FPR 8,44%, macro-F1 mới 0,62549. Full suite hiện tại: **224 test đạt** (42,34 giây, 4 warning SciPy/TabNet).
- CICIDS-2017: lượt hosted ngày 12/12 dừng tải Kaggle ở HTTP 403; sau đó đã xác minh archive public pin và tái lập Core local từ đủ 8 CSV. Test FPR 1,037%, FNR 0,0086%; xem [biên bản local](results/core-local-cpu.md). Kết quả theo dòng, không thay holdout theo ngày.
- SIMARGL: đã hoàn tất 35 lượt E1 và E5 TreeSHAP Stage 1 cho mọi alert được gate của 5 seed trên archive public SIMARGL2021 v1 (`LABEL`); xem [bảng E1](simargl-public-e1-full.md) và [bảng E5](e5-simargl-public.md). Trước split, 6.185.346 dòng thuộc nhóm hash nhãn mâu thuẫn bị loại sau khi xét nhãn toàn archive; metric unweighted theo vector duy nhất còn lại. Split ngẫu nhiên theo vector, không tương đương raw-row holdout, sensor `ALERT` hoặc capture độc lập. Sensor SIMARGL2022 vẫn báo riêng.
- E2 downstream: receipt/hash được kiểm trước khi load model; `--retry-incomplete` giữ lại log/checkpoint dở và chỉ khởi chạy lại job sau khi manifest khớp.
- E5/E6: NSL full census TreeSHAP+masks+LIME đủ 5 seed, 11.392/11.392 alert mỗi seed; CICIDS đủ 5 seed, 129.023 alert tổng. CICIDS end-to-end macro-F1 0,5406 ± 0,0356 SD; LIME R² p50 trung bình 0,2060 ± 0,0450 SD. SIMARGL public-LABEL có TreeSHAP census 5 seed và E6 Stage 1 90 anchor/5 seed; MAE LIME 0,4494 ± 0,1007 so với baseline 0,0972 ± 0,0060. E6 Stage 2 Colab T4 có 150 NSL/191 CICIDS anchor và donor stress test. KernelSHAP TabNet bổ sung trên cùng 104 alert phân tầng qua 5 model seed: additivity max < 6,7e-16; mean top-5 Jaccard liên seed 0,226–0,343 theo lớp dự đoán, thể hiện ranking chưa ổn định. Dùng cùng hash test rows và train backgrounds. Row-level output giữ local. Chưa đủ coverage explainer/tầng/dataset, không có Stage 2 SIMARGL. Không coi SHAP, LIME hoặc attention là giải thích nhân quả.
- Nghiệm thu: full suite hiện tại đạt **224 passed** trong 42,34 giây (4 warning SciPy/TabNet); CLI demo mixed/clear từ bundle đã xác minh hoàn tất; Core stage-boundary resume có 7 test mới. XAI nền đã kiểm success/failure, parity, job lifecycle và tác động tải trên 5 lượt detect đồng thời. RQ5 có top-5 name-overlap mô tả với Tables 10–12, không tái lập trực tiếp method bài báo. E1 đủ 105/105 lượt tính toán; E5 Stage 1 TreeSHAP đã census 5 seed trên ba nguồn, đối chiếu E1 receipt; E5 full Stage 2 census 5 seed trên NSL/CICIDS đã kiểm đủ. E6 Stage 1 có fidelity LIME trên cả ba nguồn, E6 Stage 2 một phần NSL/CICIDS; chưa phủ hết explainer/tầng. Capture độc lập mới còn thiếu; P0 chưa có log từng seed để tái lập; báo cáo khoa học cần nghiệm thu, nên toàn đề án chưa đóng.
