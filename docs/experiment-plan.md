# XAI-IDS: ma trận thực nghiệm và tiêu chí nghiệm thu

Xác nhận theo tài liệu bàn giao P0–P7. Nghiên cứu offline trên bộ dữ liệu có
nhãn; khả năng demo và kết luận nghiên cứu được kiểm riêng.

| Thử nghiệm | Thiết kế và tiêu chí |
|---|---|
| E1: Stage 1 | AdaBoost, KNN, MLP, Random Forest, DNN, LightGBM, Linear SVM, mỗi mô hình 5 seeds (42–46) và 3 bộ dữ liệu. Nhãn nhị phân, không resample, cùng splits trên mỗi bộ. Chọn ngưỡng trên validation ở cùng ngân sách FPR; báo FNR/FPR, F1, ROC-AUC, AP, TP/FP/TN/FN, thời gian train/suy luận. Chọn cấu hình từ validation, không từ bảng test. |
| E2: Stage 2 oracle | NSL-KDD và CICIDS-2017: TabNet none/SMOTE/k-Means SMOTE và LightGBM attack-only, 5 seeds. Chỉ resample train, val/test giữ tự nhiên và chỉ gồm tấn công. Báo macro-F1, FNR/recall/F1/support từng lớp; ghi phương pháp thực tế, fallback và tính hợp lệ của mẫu tổng hợp. |
| E3: End-to-end | Hai tầng so với TabNet một tầng và baseline mạnh được chọn từ E1. Dùng chung dữ liệu/split; giữ cả đối chiếu ngưỡng chuẩn và kết quả ở cùng ngân sách FPR, ngưỡng chọn trên validation. Phân riêng không phát hiện, gán sai loại và báo giả. Oracle E2 không thay thế E3. |
| E4: Ngưỡng và cờ xem lại | Quét ngưỡng chỉ từ validation, kiểm định trên holdout; báo cả FNR và FPR. Kiểm tra có giảm gánh nặng xem lại không khi gắn cờ thiếu tự tin; không âm thầm chuyển cảnh báo thành Normal. |
| E5: Giải thích | Stage 1: TreeSHAP cho điểm Attack và giải thích cục bộ. Stage 2: TabNet Masks/LIME theo lớp dự đoán. Dùng alert IDs đồng nhất; JSON từng cảnh báo và HTML đại diện. Tách thời gian phát hiện và thời gian giải thích. Cần ghi rõ Stage 1 LIME và Stage 2 SHAP offline có trong kế hoạch kỹ thuật nhưng không liệt kê đủ trong bảng bàn giao. |
| E6: Chất lượng XAI | Đo faithfulness với phương pháp đối chứng, agreement và stability theo mô hình/tầng/lớp, trên mẫu thật chưa dùng khi fit và perturbation hợp lệ. Kiểm additivity theo đúng output space, fidelity của LIME, p50/p95 và trường hợp thất bại. |
| Core | Cố định model, ngưỡng, scaler/encoder đã fit, schema và provenance. CLI train, detect-and-explain trên CSV chưa có nhãn; bỏ Stage 2 khi Stage 1 không alert; xuất JSON/HTML versioned trên máy sạch. Tách giới hạn đầu vào flow CSV khỏi claim IDS thời gian thực. |

**Điều chỉnh giao thức chính:** grouped-vector E1 trên SIMARGL2021 public v1 giữ các nhóm nhãn xung đột, đưa feature hash trùng vào cùng partition và chạy đủ 7 mô hình × seed 42–46. Kết quả đã được re-audit per-file ở [báo cáo E1 chính](simargl-public-grouped-vector.md) và thay 35 lượt SIMARGL đã curation nhãn archive-wide khỏi mẫu số 105/105. Đây là split vector ngẫu nhiên, không capture/session holdout; kết quả trước đó được giữ riêng trong [báo cáo lịch sử](simargl-public-e1-full.md).

**Phép bổ sung strict-forward, ngoài mẫu số gốc:** train SIMARGL2021 parts 1–2, validation/test chỉ gồm vector feature mới theo thời gian, ngưỡng chọn trên validation. Sáu mô hình seeded × 42–46 hoàn tất 30 lượt; KNN exact scikit-learn được chấm thêm một lần xác định (không nhân bản seed vì không có random state). LightGBM bắt 9/39 Port Scanning vector mới; KNN và năm mô hình còn lại không bắt được vector Attack nào. Test không có DoS. [Báo cáo](simargl-public-e1-strict-forward.md), KNN [result/receipt](results/e1-simargl2021-strict-forward/knn-exact-receipt.json) và per-seed artifacts giữ protocol rõ; kết quả không thay 35 lượt SIMARGL2021 E1 chính.

- Thiết kế chính cần 105 lượt E1 và 40 lượt E2 trước tuning. Demo rút gọn, giới hạn epoch/dòng và
  dữ liệu SIMARGL public đã chuyển schema phải ghi riêng, không thay thế thực nghiệm chính.
- NSL giữ test chuẩn; CICIDS bổ sung ngày thu thập giữ riêng vì chia từng dòng dễ lạc quan.
  Ngày thiếu một kiểu tấn công ở train vẫn có ích cho Stage 1 nhị phân, nhưng không dùng làm
  bằng chứng nhận dạng lớp chưa học ở Stage 2. Kept-day hiện đã được xem để chẩn đoán; không dùng
  kết quả đó để chọn ngưỡng rồi báo lại như một test mới độc lập.
- Theo kế hoạch hiện có, SIMARGL ưu tiên E1/XAI. Không mặc định mở rộng E2/E3 sang SIMARGL khi
  phạm vi chưa được xác nhận. Không đưa LLM vào báo cáo; 15 lớp CICIDS, bộ thứ tư và dashboard
  không nằm trên đường găng nghiệm thu.
- Không so trực tiếp FPR production với Wilson theo từng dòng: dữ liệu theo capture có tương quan.
  Chưa có SLA định lượng riêng cho demo. Ghi S1/S2 và XAI theo các chỉ số khác nhau.
