# Rà soát nghiệm thu XAI-IDS trên máy local

Mốc kiểm tra 14/12/2026. Mã gốc đang ở `fab72c7` của repo chính.
Nguồn bàn giao là thư mục `X-IDS/` tại commit
`52fd86f439347521724f0c74c802fbe034728667` của repo bàn giao. Năm tệp gốc
được lưu nguyên byte tại `docs/handoff-original/` trên máy này. Repo bàn
giao có quyền truy cập riêng, repo chính công khai. Bản sao local được loại
khỏi Git bằng `.git/info/exclude`.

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
| P0 | **Thiếu bằng chứng tái lập.** Giữ bảng trong tài liệu gốc làm hồ sơ bàn giao. Cần log từng seed và danh tính split, hoặc xác nhận dùng protocol baseline mới. |
| P1 | **Code đã kiểm trong Core.** Runner dùng metadata, FPR/FNR và val riêng. Kiểm hồi quy với baseline P0 lịch sử phụ thuộc log gốc. |
| P2 | **Có bằng chứng.** Wrapper TabNet, attack-only, fallback theo lớp, E2 40 lượt. Cần ghi lựa chọn siêu tham số từ validation và hạn chế one-hot phân số ở dữ liệu nội suy. |
| P3 | **Có bằng chứng.** Tách train theo tiến trình, cổng và kết hợp có test. CLI Core NSL/CICIDS sinh JSON/HTML, đã kiểm bundle di chuyển. |
| P4 / E1 | **Ma trận 105/105 lượt đã chạy; kiểm chuyển capture còn một phần.** 35 lượt mỗi bộ NSL, CICIDS và SIMARGL2021 public v1 `LABEL`; [kết quả, hash, support theo lớp](simargl-public-e1-full.md). Nguồn public v1 và split ngẫu nhiên theo vector không tương đương sensor `ALERT` hoặc test theo capture. Strict test theo thời gian chỉ 39 vector Attack mới, toàn Port Scanning, không có DoS ở val/test. Sensor SIMARGL2022 v1 đã kiểm và preprocess riêng, theo quyết định 14/12/2026 vẫn báo riêng, không thay thế kết quả 2021. |
| P4 / E2 | **40 lượt có bảng tổng hợp.** Oracle trên tấn công thật, 5 seed × 4 cấu hình × 2 bộ. Giữ budget TabNet gần bằng nhau và báo fallback. Checkpoint gốc và dữ liệu từng dòng không nằm trong checkout. |
| P4 / E3 | **40 tổ hợp có kết quả.** 80 dòng val/test và 160 dòng replay hai chính sách. Split CICIDS theo dòng có vector đặc trưng lặp qua train/test. Bổ sung giữ ngày và chuyển nguồn cho tầng 1, không dùng hai phép này làm bằng chứng nhận dạng dạng tấn công tầng 2. |
| P4 / E4 | **Có bằng chứng theo split hiện tại.** Ngưỡng và tải review lấy từ validation, cờ đã vào Core. Thêm đồ thị theo lớp, phân tích drift và đo lại tải review khi có capture độc lập. |
| P5 / E5 | **Một phần; Stage 1 TreeSHAP đủ 5 seed cả ba nguồn; full census đủ 5 seed NSL/CICIDS.** [NSL](e5-nsl-full-multiseed.md): 11.392/11.392 alert mỗi seed bằng TreeSHAP, masks, LIME; LIME median R² seed-level p50 dao động 0,035–0,538. [CICIDS](e5-cicids-full-multiseed.md): 129.023/129.023 alert qua năm seed bằng ba phương pháp; end-to-end macro-F1 0,5406 ± 0,0356 và LIME p50 R² 0,2060 ± 0,0450. TreeSHAP census mọi alert qua gate cho 5 seed cả NSL/CICIDS ([bảng](e5-stage1-multiseed.md)) và SIMARGL public-LABEL ([bảng và giới hạn](e5-simargl-public.md)). Có LIME tầng 1 NSL và KernelSHAP tầng 2 NSL thử nghiệm offline; global TreeSHAP/masks toàn test NSL/CIC seed 42 đã kiểm additivity. Còn chuẩn hóa fidelity các tầng/phương pháp; KernelSHAP global TabNet và E6 còn thiếu. |
| P6 / E6 | **Đã đo một phần cả hai tầng trên NSL/CICIDS; thêm Stage 1 trên SIMARGL public-LABEL.** Stage 2: 150 NSL/191 CICIDS anchor, 5 model seed × 3 LIME seed; MAE đối chứng, agreement với masks, stability, latency, support và trùng vector. Chạy full trên Colab Tesla T4; donor stress test 8 donor/anchor cho paired delta top-5 trừ random lần lượt **0,1269** NSL grouped, **0,1779** NSL standard, **0,0419** CICIDS. Stage 1: LIME P(Attack) chấm trên 24 validation vector thật; TreeSHAP additivity, top-5 Jaccard, stability, latency, per-class. LIME MAE/baseline là NSL **0,244/0,400**, CICIDS **0,630/0,212**, SIMARGL **0,449/0,097**. SIMARGL có 90 anchor, 5 seed; từng refit khớp receipt E1. Xem [kết quả SIMARGL public-LABEL](e6-simargl-public-stage1.md). Donor test không xác nhận attribution/nhân quả; phép ghép có thể vi phạm ràng buộc flow. Chưa đủ mọi explainer/perturbation, E6 Stage 2 SIMARGL và chưa đối chiếu trọn bảng 10–12 XAI-IDS. |
| Core | **Đã chạy local, chưa nghiệm thu.** Docker CPU đã ghim dependency trực tiếp; launcher E1–E6, kiểm receipt E2, NSL và CICIDS train/inference đã chạy. CPU seed 42 được tái lập trên nguồn tại chỗ; demo mixed/clear qua JSON/HTML và benchmark phát hiện→XAI 3 lượt đã kiểm. `train --resume` nay chỉ tái sử dụng stage khi receipt nguồn/cấu hình/code/runtime và toàn bộ artifact hash khớp; partial/invalid stage được archive và chạy lại. Đây là resume ở ranh giới stage, chưa phục hồi giữa epoch TabNet. Xác nhận demo một seed không phải thêm 35 lượt E1/E2/E3 hay bằng chứng tổng quát hóa. |
| P7 | **Tùy chọn theo kế hoạch gốc.** CICIDS chi tiết và UNSW-NB15. |
| P8 | **Có báo cáo tổng hợp nghiên cứu và đầu ra bảng/hình tự sinh.** [Tổng hợp](research-results-synthesis.md), [handoff](HANDOFF.md); report mặc định sinh 13 CSV/6 PNG; với ba receipt E6 Stage 1 đã xuất và kiểm tra **16 CSV/9 PNG**. SIMARGL receipt kiểm source/split/seed/support/refit parity. Luận văn/báo cáo nghiệm thu chính thức và phê duyệt chuyên gia vẫn chưa có. |

## Câu hỏi nghiên cứu

| Câu hỏi | Bằng chứng và phần còn mở |
|---|---|
| RQ1 · FNR lớp hiếm của hai tầng | E3 đã có kết quả theo lớp và macro-F1. Cấu hình TabNet hai tầng thấp hơn LightGBM một tầng về macro-F1 trong hai chính sách đã đo. Báo riêng lỗi lọt cổng và lỗi sai loại, cùng support và độ lệch chuẩn. Cần đánh giá trên capture mới để bàn khả năng tổng quát. |
| RQ2 · k-Means SMOTE cho lớp hiếm | E2 cho thấy lợi ích tùy lớp/dataset. NSL U2R có 67 mẫu test, recall cải thiện với k-Means SMOTE trong nhóm TabNet, còn macro-F1 toàn bộ ưu tiên LightGBM attack-only. Nêu rõ fallback và kiểm tính hợp lệ của mẫu nội suy. |
| RQ3 · Giải thích kịp thời | E5 full NSL giải thích đủ mọi alert cho 5 seed; đo riêng latency XAI và detect→XAI. Stage 1 E6 LIME trên anchor thật mất **229,9 ± 5,0 ms/alert** NSL grouped và **84,5 ± 5,9 ms/alert** CICIDS; TreeSHAP lần lượt **1,72 ± 0,04** và **1,97 ± 0,13 ms/alert**. Máy local CPU một thread, không phải SLA hoặc concurrent-load benchmark. |
| RQ4 · Faithfulness, agreement, stability | Stage 2 E6: 150 NSL/191 CICIDS anchor × 5 model × 3 LIME; MAE aggregate LIME cao hơn đối chứng hằng trên cả hai bộ. Donor stress test trên Colab T4 cho paired delta top-5 trừ random **0,1269 / 0,1779 / 0,0419** (NSL grouped/standard, CICIDS standard). Stage 1 E6 trên cùng mẫu: LIME lợi thế **+0,1566 ± 0,0000** NSL nhưng **−0,4181 ± 0,0067** CICIDS; SIMARGL public-LABEL **−0,3521 ± 0,1023** trên 90 anchor. TreeSHAP top-5 Jaccard **0,258/0,273/0,366**, Jaccard qua seed LIME **0,326/0,368/0,431**. Donor test không chứng minh attribution; cần perturbation giữ cấu trúc và explainer/tầng còn thiếu. E6 SIMARGL dùng split E1 đã qua curation/được dùng trước, không phải independent holdout. |
| RQ5 · Đặc trưng theo dạng tấn công | Đã xuất global TreeSHAP theo lớp thật và TabNet masks theo lớp thật/lớp dự đoán trên test NSL/CIC seed 42; SIMARGL public-LABEL có global TreeSHAP Stage 1 theo lớp thật ở năm seed. Báo support/additivity; cần thống nhất bảng đối chiếu theo bài 2024, KernelSHAP global TabNet và đánh giá E6; support lớp hiếm làm ranking bất định. |

## Thứ tự triển khai

1. Chuyển sang runtime CPU local, khóa seed/split/budget và giữ ghi nhận CI lịch sử. Xác minh nguồn bằng hash trước khi train.
2. Bảo vệ receipt/model downstream và hoàn tất kiểm hồi quy với bundle local.
3. Tách trả kết quả phát hiện khỏi chờ XAI. Kiểm tính nhất quán của quyết định, báo cáo và số đo trên dữ liệu thật.
4. Xuất bảng và đồ thị từ artifact đã kiểm. Bổ sung global XAI theo lớp và làm rõ trường hợp thiếu bằng chứng.
5. **Đã hoàn tất ma trận SIMARGL2021 public-LABEL:** 35/35 lượt, seed 42–46, support theo lớp và hash trong [báo cáo kết quả](simargl-public-e1-full.md). SIMARGL2022 sensor tiếp tục báo riêng. Nếu có capture mới, khóa trước protocol nhóm capture và chỉ điều chỉnh trên train/validation; không tái sử dụng strict test đã xem làm test mới.
