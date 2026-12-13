# XAI-IDS: một chỗ theo dõi công việc

`main` là mốc tiếp quản hiện tại. Xem [bàn giao cập nhật 13/12/2026](HANDOFF.md) để biết bằng chứng và giới hạn. Các nhánh lịch sử chỉ dùng để truy vết.

Đọc [bản tổng hợp kết quả hiện có](research-results-synthesis.md) trước; tài liệu ghi rõ kết quả chính và phần chưa đủ điều kiện nghiệm thu.

| Mốc | Bằng chứng và phần còn lại |
|---|---|
| P0–P3 | Mốc bàn giao gộp tới P3. Chưa kiểm chứng độc lập log P0 từng seed của bên bàn giao. |
| E1 | [105 lượt pilot](e1-stage1-pilot.md) và hai ma trận đầy đủ: [35 lượt NSL](e1-nsl-full.md), [35 lượt CICIDS](e1-cic-uncapped.md). Đã [kiểm SIMARGL2021 public](simargl-public-archive.md), nguồn này có `LABEL`, không phải sensor bàn giao có `ALERT`; baseline giữ ngày chỉ có 39 vector Attack mới. Đã xác minh/preprocess riêng [sensor SIMARGL2022 v1](simargl2022-sensor-source.md), nhưng theo quyết định 13/12/2026 không tính vào mẫu số nghiệm thu. **Ma trận chính vẫn 70/105; còn 35 lượt SIMARGL2021.** |
| E2 | [40 lượt attack-only](e2-matched-results.md), hai bộ đầy đủ sau tiền xử lý; CICIDS chia theo dòng. |
| E3 | [40 đánh giá end-to-end](e3-matched-results.md) và [giao thức](e3-matched-fpr.md). Không gộp kết quả oracle Stage 2 với kết quả end-to-end. |
| E4 | [Ngưỡng FPR](p4-threshold-audit.md) và [giữ riêng ngày thu thập CICIDS](cicids-day-holdout.md) và [cờ xem lại với 5 seed](e4-review-flag.md). |
| E5–E6 | [E5 đủ 11.392 cảnh báo NSL seed 42](e5-nsl-full.md) và [pilot E6](e6-explanation-quality.md) trên NSL; [E5 đủ 25.827 cảnh báo CICIDS seed 42](e5-cicids-full.md) và [pilot E6 CICIDS](e6-cicids-pilot.md) với split theo dòng. [Pilot TreeSHAP tầng 1 trên SIMARGL](simargl-stage1-xai.md) giữ riêng ngày. [LIME tầng 1 tùy chọn trên NSL](nsl-stage1-lime.md) đã kiểm. [KernelSHAP tầng 2 offline trên NSL](nsl-stage2-kernelshap.md) là pilot 8 cảnh báo; chưa kiểm định đầy đủ cả ba bộ. [E6 hàng xóm thật](e6-real-neighbors.md) trên NSL/CICIDS cho thấy LIME chuẩn kém đối chứng hằng trung bình ở cả năm seed. |
| Core | Có [runtime CPU local](local-runtime.md), [chuỗi E1–E6](local-runtime.md#chạy-các-giai-đoạn-e1e6-theo-thứ-tự), kiểm receipt E2 và launcher phục hồi job dang dở. Đã train mới từ dữ liệu nguồn, chạy CLI mixed/clear và global XAI trên toàn test split NSL/CICIDS seed 42; CICIDS là bổ sung một seed, không thay ma trận 35 lượt. [Biên bản CPU, additivity và đo detect→XAI](results/core-local-cpu.md). Chưa có raw SIMARGL. |

[Ma trận đầy đủ và tiêu chí](experiment-plan.md). Không đồng nhất chạy thử với nghiệm thu.

[Checklist nghiệm thu](acceptance-checklist.md) · [Kịch bản demo NSL đã diễn tập](demo-nsl-runbook.md).

[Đối chiếu nguồn SIMARGL và ứng viên test độc lập](data-provenance-and-holdout.md).

[Kiểm tương thích CICIDS 2017→2018](cicids-cross-version-preflight.md): không dùng checkpoint 15 cột để chấm 2018. [Phép chuyển nguồn improved 7 đặc trưng](cicids-improved-transfer-full.md) đã chấm đủ 10 ngày, 63.195.145 dòng, FPR 0,0345%, FNR 97,0894%; không cần chạy lại để đóng mốc này.

## Kiểm chứng lịch sử và môi trường local

- Môi trường hiện tại dùng [Docker CPU trên máy local](local-runtime.md). Bốn workflow train/test/Kaggle cũ đã được gỡ khỏi cây mã nguồn.
- NSL-KDD: [tái lập CPU độc lập seed 42](results/core-nsl-hosted-cpu.md) và lượt local bổ sung trong [biên bản Core local](results/core-local-cpu.md); test FPR 8,44%, macro-F1 mới 0,62549. Full suite hiện tại: **175 test đạt**.
- CICIDS-2017: lượt hosted ngày 12/12 dừng tải Kaggle ở HTTP 403; sau đó đã xác minh archive public pin và tái lập Core local từ đủ 8 CSV. Test FPR 1,037%, FNR 0,0086%; xem [biên bản local](results/core-local-cpu.md). Kết quả theo dòng, không thay holdout theo ngày.
- SIMARGL: nguồn sensor SIMARGL2022 đã xác minh nhưng được giữ riêng; SIMARGL2021 public khác schema `LABEL`, còn source theo đề cương chưa có 35 lượt full hợp lệ. Giữ số nghiệm thu ở 70/105 cho tới khi chạy đúng nguồn/giao thức SIMARGL2021 được chấp nhận.
- E2 downstream: receipt/hash được kiểm trước khi load model; `--retry-incomplete` giữ lại log/checkpoint dở và chỉ khởi chạy lại job sau khi manifest khớp.
- E5/E6: hoàn thiện coverage theo tầng, lớp, seed; báo fidelity, stability, agreement, latency và lỗi, đối chiếu baseline. Không coi LIME hoặc attention là giải thích nhân quả.
- Nghiệm thu: full suite **175 test đạt**; bundle di chuyển và review policy đã có kiểm tra trước đó. Còn 35 lượt E1 SIMARGL2021, hoàn thiện coverage E5/E6 đủ seed và viết/tổng hợp báo cáo khoa học; chưa nghiệm thu toàn bộ.
