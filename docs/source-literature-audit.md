# Audit tài liệu bàn giao và bài báo nền

**Rà soát:** 19/12/2026 · **Nguồn gốc:** năm tài liệu được lưu nguyên byte tại `docs/handoff-original/`; hash và provenance xem [index](handoff-original-index.md). Nội dung dưới đây ghi lại phạm vi, phương pháp, số liệu bảng và điểm cần phân biệt với kết quả của repo; nó không coi kết quả công bố là kết quả chạy lại.

## 1. Tài liệu bàn giao

| Tài liệu | Nội dung cốt lõi | Hệ quả cho repo |
|---|---|---|
| `Tai_Lieu_Ban_Giao_XAI_NIDS.docx` | Trạng thái chuyển giao 08/12/2026; P0–P3 được ghi xong, P4–P6 còn mở, Core mới; yêu cầu CLI train/detect/explain/report, artifacts có preprocessing/model/metadata, tự chạy thí nghiệm, không LLM. | Không lấy nhãn DONE làm bằng chứng; đối chiếu artifacts và receipts. Bản sửa đề cương loại bỏ LLM, nên không cần sinh giải thích bằng LLM. |
| `ThachTuanCuong_Decuong.pdf` | Đề tài XAI giải thích cảnh báo; nguồn dự kiến CICIDS-2017, RoEduNet-SIMARGL2021, NSL-KDD; LightGBM nhị phân, TabNet attack-only, k-Means SMOTE, SHAP/LIME/attention, đánh giá thực nghiệm và viết 3 chương. Bản giải trình sửa đổi 26/09/2026 yêu cầu bỏ nội dung prompt/LLM, tập trung phát hiện tấn công và giải thích. | Giữ đúng ba nguồn chính; xác nhận `SIMARGL2021` public v1 `LABEL` theo lựa chọn của người vận hành; báo riêng `SIMARGL2022 ALERT`. Không nhập Stage 2 SIMARGL nếu nguồn/nhãn không phù hợp. |
| `TWO_STAGE_PLAN.md` | P0–P8, E1–E6, RQ1–RQ5; Stage 1 gate, Stage 2 attack-only, resampling chỉ train, threshold validation, metrics theo lớp, XAI và runtime/faithfulness. | Dùng làm checklist protocol; threshold/transform/model không fit bằng test; tách oracle Stage 2 khỏi end-to-end. |
| `XAI-IDS.pdf` | Framework 7 model/3 dataset, SHAP global + SHAP/LIME local, top model/attack features, benchmark feature selection, runtime. 41 trang, gồm Tables 1–20, Appendices A–E và 99 references. | Là nguồn đối chiếu feature và baseline, không phải số liệu mới của repo. Bài dùng split/configuration và subset feature riêng. Xem chi tiết phần 2. |
| `XI2S-IDS.pdf` | Hai tầng LightGBM binary → BiLSTM attack classifier; thử CNN-BiLSTM, SMOTE, SHAP Stage 1; dữ liệu CICIDS2017 và UNSW-NB15. 28 trang, Tables 1–13 và 68 references. | Là tham khảo thiết kế, không phải bằng chứng hai tầng thắng trên dataset/config của đề án. Bài ghi live testing là hướng tiếp theo. Xem chi tiết phần 3. |

## 2. XAI-IDS: Arreche, Guntur & Abdallah (2024)

**Nguồn:** *Applied Sciences*, 14(10), 4170, DOI [10.3390/app14104170](https://doi.org/10.3390/app14104170); full PDF trong archive handoff.

### Phạm vi và pipeline

- Bảy classifier: Random Forest, DNN, AdaBoost, SVM, KNN, MLP, LightGBM.
- Ba dataset: CICIDS-2017, RoEduNet-SIMARGL2021 và NSL-KDD.
- Pipeline tải dataset, chọn cột, normalize, train/test, metrics, SHAP global graphs, LIME/SHAP local, tổng hợp top feature theo model và attack type.
- Bài mô tả 70% train/30% test. Phần preprocessing nói normalization trước khi mô tả split; trích đoạn không xác định rõ fit scaler chỉ trên train, nên audit này không suy ra leakage nhưng cũng không dùng paper làm chứng cứ cho protocol train-only.
- Metrics: accuracy, precision, recall, F1, MCC, balanced accuracy, ROC-AUC và runtime.

### Bảng và kết quả được kiểm

| Bảng | Nội dung/điểm cần nhớ |
|---|---|
| 1–3 | Feature descriptions của SIMARGL, CICIDS, NSL; CICIDS features gồm packet length/bytes/port; SIMARGL gồm duration, TCP window, flags; NSL gồm service/bytes/host rates. |
| 4 | Overall top features theo dataset; ví dụ `TCP_WIN_MSS_IN`, `Destination Port`, `dst_host_same_srv_rate`. |
| 5 | Basic stats theo bài: CICIDS 2.775.364 dòng/78 features/7 labels; SIMARGL 31.433.875/29/3; NSL 148.517/41/5. Tỷ lệ lớp hiếm được liệt kê; các count này gắn với phiên bản/corpus của bài, không thay inventory của repo. |
| 6–8 | So sánh 7 model với top-15 và full features. Kết quả phụ thuộc dataset/model; không có feature count thiết lập nào thắng cho mọi trường hợp. |
| 9 | Accuracy theo từng attack type; thể hiện model ranking thay đổi theo dataset/lớp. |
| 10–12 | Top-5 theo attack type; là nguồn của phép so overlap trong RQ5. SIMARGL nhấn `TCP_WIN_SCALE_IN`; CICIDS nhấn `Destination Port`; NSL có host/service/count features. |
| 13 | Feature mapping thủ công giữa dataset; schema không đồng nhất. |
| 14–15 | Training/prediction runtimes và SHAP/LIME runtimes; các explainer có scaling khác nhau theo model/sample count, đặc biệt KNN/ADA/SVM có chi phí cao trong một số cỡ mẫu. |
| 16–18 | So sánh top features từ XAI với information gain/K-best trên các dataset. Không phải protocol cross-validation hay transfer test của repo. |
| 19 | Micro-experiment về normalization trên DNN/SVM/RF; outcomes khác nhau theo dataset/model. |
| 20 | Comparison framework dimensions với related work. |

### Giới hạn do chính bài báo nêu

- Phần giải thích con người trong các ví dụ minh họa không được tạo tự động bởi code; generative-AI report được nêu là hướng mở. Đề án hiện tại đã loại LLM theo giải trình đề cương và không cần tái hiện hướng này.
- Human evaluation/expert feedback được nêu là hướng phát triển trong phần discussion.
- Bài nêu khả năng bias/contamination ở `Destination Port` và `TCP_WIN_SCALE_IN`, và gợi ý gắn caveat vào explanation.
- Kết luận về chi phí thấp chỉ đúng theo model/hardware/sample sizes trong paper; không phải SLA production.
- Metric table/feature overlap không chứng minh analyst utility hoặc causal validity.

## 3. XI2S-IDS: Mahmoud, Youssef & Abdel-Hamid (2025)

**Nguồn:** *Future Internet*, 17(1), 25, DOI [10.3390/fi17010025](https://doi.org/10.3390/fi17010025); full PDF trong archive handoff.

### Thiết kế và môi trường

- Stage 1 so sánh tám bộ phân loại binary (LinearSVC, ba SGD loss, Decision Tree, Random Forest, XGBoost, LightGBM), tuning bằng Optuna; chọn LightGBM.
- Stage 2 chỉ train trên attack rows; BiLSTM và CNN-BiLSTM được so sánh có/không SMOTE; bài chọn BiLSTM+SMOTE.
- XAI: global SHAP cho binary Stage 1. Bài không đưa LIME/TabNet masks hoặc E6 fidelity/SOC ratings.
- Mô tả preprocessing StandardScaler/OneHotEncoder rồi split binary 80/20; validation 75/25 từ train cho tuning/early stopping ở multiclass. Bài trích không nói đủ chi tiết scaler fit trên partition nào; không kết luận có hay không leakage từ văn bản đó.
- Environment paper: Intel i7, 16 GB RAM, Nvidia RTX 2080 Ti, Python 3.7.13, TensorFlow 1.13.2, scikit-learn 1.0.2.
- Dataset scope: CICIDS2017 và UNSW-NB15; không có SIMARGL. CICIDS source ở bài ghi 2.273.097 normal + 557.646 attack (tổng 2.830.743); UNSW-NB15 dùng complete 2.540.047 record theo mô tả paper.

### Bảng kết quả được kiểm

| Bảng | Nội dung/điểm cần nhớ |
|---|---|
| 1–2 | Attack names/frequencies cho UNSW/CICIDS; phần hiếm gồm Heartbleed, Infiltration, Web attacks, Worms. |
| 3 | Search range/hyperparameters binary models, gồm LightGBM. |
| 4–5 | Binary results; LightGBM CICIDS FNR 0,0004/FPR 0,0025; UNSW FNR 0,019/FPR 0,002. |
| 6–7 | Per-class precision/recall/F1 cho two-stage và single-stage benchmark. Một số rare classes cải thiện; một số vẫn kém/khó. Kết quả không đồng nhất với repo E3. |
| 8–9 | Binary comparison với related work. |
| 10–11 | Low-frequency class FNR; Heartbleed 20% vs 100%, Infiltration 33,33% vs 100%; một số attack classes vẫn FNR cao, ví dụ Web Attack SQL injection 100% trong cả hai setup. |
| 12–13 | Comparison với related multi-class research; cross-study numbers phụ thuộc benchmark/split. |

### Giới hạn do chính bài báo nêu

- SMOTE có overfitting risk; synthetics có thể không biểu diễn traffic thật.
- SHAP compute cost có thể cản trở high-throughput real-time deployment.
- Authors ghi live real-time testing, giảm Stage 1 FNR và attack-class correlations là future work.
- Threshold/metrics và architecture comparison được paper báo trên dataset riêng; không thể dùng để tuyên bố hai tầng tốt hơn cho dataset/split/metric của đề án.

## 4. Quyết định áp dụng cho nghiên cứu hiện tại

1. XAI-IDS paper dùng làm scientific context và feature-reference table; overlap report trong repo chỉ là mô tả tên feature. Do paper cảnh báo bias, không mô tả top feature như attack signature hoặc nguyên nhân.
2. XI2S-IDS paper dùng làm architectural precedent; kết quả repo được đánh giá độc lập theo fixed protocol, không chép/scale lại paper metrics.
3. Mẫu số chính giữ CICIDS-2017, NSL-KDD, SIMARGL2021 public v1 `LABEL` như đã thống nhất; SIMARGL2022 v1 `ALERT` báo riêng.
4. Kết quả nội bộ sử dụng train-only transforms, validation-only threshold selection và training-only Stage 2 resampling, theo receipts/runbooks. Không suy rộng protocol này cho paper nếu full text không xác định điều đó.
5. Human/SOC usefulness và live-system performance vẫn là câu hỏi mở; không xem ví dụ hình, explanation coverage hoặc software tests là evidence về các tiêu chí này.

## 5. Khóa kiểm tài liệu

PDFs được trích xuất đầy đủ theo trang và các trang có bảng/hình đã render để rà bố cục. File nguồn được giữ bất biến; xem [hash index](handoff-original-index.md). Bản thảo đề án có phần tổng hợp từ audit này tại [thesis draft](thesis-draft.md).
