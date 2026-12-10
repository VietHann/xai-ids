# XAI-IDS: một chỗ theo dõi công việc

Dùng nhánh làm việc hiện có `e2-matched-budget` cho các mốc tiếp theo.
Các nhánh mốc cũ được giữ để truy vết; không cần đổi sang từng nhánh để đọc.
`main` chưa thay đổi.

| Mốc | Bằng chứng và phần còn lại |
|---|---|
| P0–P3 | Mốc bàn giao gộp tới P3. Chưa kiểm chứng độc lập log P0 từng seed của bên bàn giao. |
| E1 | [105 lượt pilot](e1-stage1-pilot.md) và [35 lượt NSL đầy đủ](e1-nsl-full.md). [12 lượt CICIDS tách ngày](cicids-day-baselines.md) (3 mô hình × 4 fold × 1 seed). Đã [kiểm 40.263.811 dòng SIMARGL public](simargl-public-archive.md) và chạy [LightGBM giữ riêng theo thời gian](simargl-forward-stage1.md): FPR test strict 1,20%, bỏ sót 30/39 vector mới. Chưa có bảng đầy đủ của CICIDS/SIMARGL tương đương NSL. |
| E2 | [40 lượt attack-only](e2-matched-results.md), hai bộ đầy đủ sau tiền xử lý; CICIDS chia theo dòng. |
| E3 | [40 đánh giá end-to-end](e3-matched-results.md) và [giao thức](e3-matched-fpr.md). Không gộp kết quả oracle Stage 2 với kết quả end-to-end. |
| E4 | [Ngưỡng FPR](p4-threshold-audit.md) và [giữ riêng ngày thu thập CICIDS](cicids-day-holdout.md) và [cờ xem lại với 5 seed](e4-review-flag.md). |
| E5–E6 | [E5 đủ 11.392 cảnh báo NSL seed 42](e5-nsl-full.md) và [pilot E6](e6-explanation-quality.md) trên NSL; [E5 đủ 25.827 cảnh báo CICIDS seed 42](e5-cicids-full.md) và [pilot E6 CICIDS](e6-cicids-pilot.md) với split theo dòng. [Pilot TreeSHAP tầng 1 trên SIMARGL](simargl-stage1-xai.md) giữ riêng ngày. [LIME tầng 1 tùy chọn trên NSL](nsl-stage1-lime.md) đã kiểm. [KernelSHAP tầng 2 offline trên NSL](nsl-stage2-kernelshap.md) là pilot 8 cảnh báo; chưa kiểm định đầy đủ cả ba bộ. |
| Core | [CSV đặc trưng thô NSL](core-nsl-raw-csv.md) khớp chính xác trên 22.544 dòng test và đã demo detect-and-explain. [CLI tự train và demo lại NSL](core-nsl-reproduce.md) không cần checkpoint cũ; [CSV raw CICIDS](core-cicids-raw-csv.md) đã kiểm trên 277.776 dòng test với checkpoint cũ; [CLI CICIDS dựng lại từ 8 CSV](core-cicids-reproduce.md) đã kiểm, FPR test theo dòng 1,037%; chưa có raw SIMARGL. |

[Ma trận đầy đủ và tiêu chí](experiment-plan.md). Không đồng nhất chạy thử với nghiệm thu.

[Checklist nghiệm thu](acceptance-checklist.md) · [Kịch bản demo NSL đã diễn tập](demo-nsl-runbook.md).

[Đối chiếu nguồn SIMARGL và ứng viên test độc lập](data-provenance-and-holdout.md).

[Kiểm tương thích CICIDS 2017→2018](cicids-cross-version-preflight.md): chưa dùng checkpoint 15 cột để chấm 2018.
