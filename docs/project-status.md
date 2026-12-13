# XAI-IDS: một chỗ theo dõi công việc

`main` là mốc tiếp quản hiện tại. Xem [bàn giao ngày 11/12/2026](HANDOFF.md) để biết bằng chứng và giới hạn. Các nhánh lịch sử chỉ dùng để truy vết.

| Mốc | Bằng chứng và phần còn lại |
|---|---|
| P0–P3 | Mốc bàn giao gộp tới P3. Chưa kiểm chứng độc lập log P0 từng seed của bên bàn giao. |
| E1 | [105 lượt pilot](e1-stage1-pilot.md) và [35 lượt NSL đầy đủ](e1-nsl-full.md). [12 lượt CICIDS tách ngày](cicids-day-baselines.md) (3 mô hình × 4 fold × 1 seed). Đã [kiểm 40.263.811 dòng SIMARGL public](simargl-public-archive.md) và chạy [LightGBM giữ riêng theo thời gian](simargl-forward-stage1.md): FPR test strict 1,20%, bỏ sót 30/39 vector mới. Đã hoàn thành [35 lượt CICIDS không cắt dòng](e1-cic-uncapped.md); tổng 70/105 lượt chính. Còn 35 lượt trên nguồn SIMARGL được chấp nhận. |
| E2 | [40 lượt attack-only](e2-matched-results.md), hai bộ đầy đủ sau tiền xử lý; CICIDS chia theo dòng. |
| E3 | [40 đánh giá end-to-end](e3-matched-results.md) và [giao thức](e3-matched-fpr.md). Không gộp kết quả oracle Stage 2 với kết quả end-to-end. |
| E4 | [Ngưỡng FPR](p4-threshold-audit.md) và [giữ riêng ngày thu thập CICIDS](cicids-day-holdout.md) và [cờ xem lại với 5 seed](e4-review-flag.md). |
| E5–E6 | [E5 đủ 11.392 cảnh báo NSL seed 42](e5-nsl-full.md) và [pilot E6](e6-explanation-quality.md) trên NSL; [E5 đủ 25.827 cảnh báo CICIDS seed 42](e5-cicids-full.md) và [pilot E6 CICIDS](e6-cicids-pilot.md) với split theo dòng. [Pilot TreeSHAP tầng 1 trên SIMARGL](simargl-stage1-xai.md) giữ riêng ngày. [LIME tầng 1 tùy chọn trên NSL](nsl-stage1-lime.md) đã kiểm. [KernelSHAP tầng 2 offline trên NSL](nsl-stage2-kernelshap.md) là pilot 8 cảnh báo; chưa kiểm định đầy đủ cả ba bộ. [E6 hàng xóm thật](e6-real-neighbors.md) trên NSL/CICIDS cho thấy LIME chuẩn kém đối chứng hằng trung bình ở cả năm seed. |
| Core | [CSV đặc trưng thô NSL](core-nsl-raw-csv.md) khớp chính xác trên 22.544 dòng test và đã demo detect-and-explain. [CLI tự train và demo lại NSL](core-nsl-reproduce.md) không cần checkpoint cũ; [CSV raw CICIDS](core-cicids-raw-csv.md) đã kiểm trên 277.776 dòng test với checkpoint cũ; [CLI CICIDS dựng lại từ 8 CSV](core-cicids-reproduce.md) đã kiểm, FPR test theo dòng 1,037%; chưa có raw SIMARGL. |

[Ma trận đầy đủ và tiêu chí](experiment-plan.md). Không đồng nhất chạy thử với nghiệm thu.

[Checklist nghiệm thu](acceptance-checklist.md) · [Kịch bản demo NSL đã diễn tập](demo-nsl-runbook.md).

[Đối chiếu nguồn SIMARGL và ứng viên test độc lập](data-provenance-and-holdout.md).

[Kiểm tương thích CICIDS 2017→2018](cicids-cross-version-preflight.md): không dùng checkpoint 15 cột để chấm 2018. [Phép chuyển nguồn improved 7 đặc trưng](cicids-improved-transfer-full.md) đã chấm đủ 10 ngày, 63.195.145 dòng, FPR 0,0345%, FNR 97,0894%; không cần chạy lại để đóng mốc này.

## Kiểm chứng lịch sử và môi trường local

- Môi trường hiện tại dùng [Docker CPU trên máy local](local-runtime.md). Bốn workflow train/test/Kaggle cũ đã được gỡ khỏi cây mã nguồn.
- NSL-KDD có [bằng chứng tái lập CPU độc lập seed 42 ngày 11/12/2026](results/core-nsl-hosted-cpu.md), 12 targeted tests, test macro-F1 0,62367 và FPR test 8,44%. Hai file local khớp SHA-256 lượt đó. Chưa xác nhận hash với bản bàn giao gốc.
- CICIDS-2017: [lượt hosted cuối ngày 12/12/2026](https://github.com/VietHann/xai-ids/actions/runs/48915794954) dừng tại bước Kaggle tải dữ liệu với HTTP 403. Việc tái lập độc lập chuyển sang local và cần xác minh trước tám CSV nguồn.
- SIMARGL: còn 35 lượt E1 chính; cần xác nhận nguồn và ý nghĩa nhãn ALERT/LABEL trước khi chạy, không thay thế âm thầm.
- E2 downstream: kiểm receipt và hash dữ liệu/model trước replay; thêm regression tests nếu phát hiện thiếu.
- E5/E6: hoàn thiện coverage theo tầng, lớp, seed; báo fidelity, stability, agreement, latency và lỗi, đối chiếu baseline. Không coi LIME hoặc attention là giải thích nhân quả.
- Nghiệm thu: chạy full suite, kiểm bundle di chuyển và review policy end-to-end; tổng hợp bảng kết quả và giới hạn. Chưa nghiệm thu toàn bộ.
