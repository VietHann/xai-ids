# Audit theo 10 yêu cầu tiếp nhận dự án

**Cập nhật: 15/12/2026.** Đây là traceability audit theo prompt tiếp nhận gốc, không phải tuyên bố nghiệm thu toàn đề án. “Đã kiểm” chỉ áp dụng cho phạm vi và artifact được dẫn.

| # | Yêu cầu | Trạng thái hiện tại | Bằng chứng và phần còn mở |
|---|---|---|---|
| 1 | Giữ repo `xai-ids` làm source chính; không trộn nguyên repo bàn giao | Đã làm | Lịch sử bàn giao được giữ để truy vết; source/code hiện tại ở repo chính. Tài liệu gốc lưu tại [handoff-original](handoff-original-index.md). |
| 2 | Đọc tài liệu bàn giao, source/docs/history/tests và đối chiếu yêu cầu | Đã làm; audit đã lưu | [Checklist đối chiếu tài liệu gốc](local-research-checklist.md), [audit P0 lịch sử](p0-evidence-audit.md) và [chỉ mục/hash năm tài liệu](handoff-original-index.md). |
| 3 | Kiểm hiện trạng P0–P8, E1–E6, RQ1–RQ5 theo bằng chứng | Đã làm; tiếp tục cập nhật | [Checklist nghiệm thu](acceptance-checklist.md), [ma trận pha](experiment-plan.md), [báo cáo RQ1–RQ5](final-research-report.md). P0 lịch sử thiếu receipt; P0 hiện tại có rerun riêng. |
| 4 | Chuyển train/test/run sang local, loại bỏ Actions train, kiểm môi trường và resume | Đã làm phần chính | [Runtime local](local-runtime.md) và [môi trường local](results/core-local-cpu.md); workflow GitHub train/Kaggle đã gỡ. Runtime máy local là Docker CPU, không có CUDA; Colab T4 được dùng cho các job GPU đã nêu. Resume tới ranh giới stage, không giữa epoch. |
| 5 | Giữ kiến trúc LightGBM gate → TabNet attack-only và XAI; không LLM | Đã triển khai, một phần phạm vi dataset | [E2/E3](e2-matched-results.md) và [Core CLI](core-nsl-reproduce.md). Không tích hợp LLM. SIMARGL chỉ Stage 1/alert explanations theo thiết kế gốc; Stage 2 không thuộc scope của bộ này. |
| 6 | Hoàn thiện E1–E6 trên nguồn đã chốt, gồm bảng/metrics/giới hạn | Ma trận chính đã có; E6 và kiểm chuyển capture còn giới hạn | [E1](e1-nsl-full.md), [CICIDS](e1-cic-uncapped.md), [SIMARGL2021 public-LABEL](simargl-public-e1-full.md); [E2](e2-matched-results.md), [E3](e3-matched-results.md), [E4](e4-review-flag.md), [E5](e5-alert-explanations.md), [E6](e6-real-neighbors.md). P0 current 105/105 tại [P0 rerun](p0-current-rerun.md). Donor top/random proximity diagnostic đã chạy 150/191 anchor cho một seed; vẫn không kiểm giao thức hoặc ràng buộc liên trường. Không có capture mới chưa xem; E6 chưa có SOC rating hoặc faithfulness intervention giữ đầy đủ quan hệ flow. Packet mù pilot 13 case/33 explanation và hai phiếu độc lập trong `.local/` đã sẵn sàng; chưa có reviewer rating. |
| 7 | Không leakage; báo seed, support/lớp hiếm; không dựng số liệu hoặc tuyên bố quá mức | Đã kiểm trong protocols/artifacts, có giới hạn nguồn | Runner kiểm input, split và hash; test không dùng để chọn threshold. P0 metrics theo seed/lớp/confusion ở [artifact table](results/p0-current-v2/). SIMARGL public curation xem nhãn toàn archive trước split; CICIDS row split có thể chứa vector lặp; các điều kiện này được nêu rõ và không gọi là capture holdout. |
| 8 | CLI train/package/load/detect/explain, JSON/HTML và chạy study/report | Đã chạy cho luồng flow CSV trên NSL/CICIDS | [Core NSL](core-nsl-reproduce.md), [Core CICIDS](core-cicids-reproduce.md), [launcher E1–E6](local-runtime.md), [async XAI](core-async-xai.md). Chưa nhận PCAP/live traffic, chưa SLA; không gọi demo CSV là triển khai IDS trực tiếp. |
| 9 | Unit/integration/e2e, data/model/XAI/performance/resume checks | Đã kiểm trong phạm vi có ghi nhận | [Full suite 15/12/2026](results/test-suite-20261215.md): 238 passed, 4 warnings, 62,12 giây. Có demo/bundle parity, receipt checks, additivity, async worker lifecycle, benchmark, stage-boundary resume và kiểm tar an toàn cho runner Colab. Đây không thay SOC review hoặc holdout dữ liệu độc lập. |
| 10 | Làm việc trực tiếp, ghi tiến độ, commit theo nhóm, không xóa kết quả hợp lệ | Đang tuân thủ | Thay đổi P0 và audit được commit riêng; các kết quả raw/model bị loại khỏi Git. Năm file `X-IDS/` của người dùng vẫn staged, không nằm trong các commit mới. Commit chưa push lên remote. |

## Điều kiện còn cần để tuyên bố nghiệm thu toàn bộ

1. Capture độc lập chưa dùng, có Normal và Attack, nhãn/provenance được kiểm và split theo session/capture.
2. Hai reviewer IDS/SOC thực hiện protocol mù trong [E6 review protocol](e6-soc-review-protocol.md); packet 13 case đã sẵn sàng nhưng chưa có rating.
3. Nếu vẫn yêu cầu deletion faithfulness mạnh hơn: cần protocol thay thế mẫu feature sao cho giữ ràng buộc flow, rồi chạy và báo support/ca thất bại. Donor replacement hiện tại là stress test; hybrid rows có thể không hợp lệ.
4. SLA/throughput trên workload thực và phê duyệt nghiệm thu của bên phụ trách.

Không tự lấp các điều kiện trên bằng cách gọi lại test đã xem là độc lập, dùng benchmark mô phỏng làm SOC load, hoặc trình bày attribution như quan hệ nhân quả.
