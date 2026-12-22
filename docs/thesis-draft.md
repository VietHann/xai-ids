# HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG

## ĐỀ ÁN TỐT NGHIỆP THẠC SĨ KỸ THUẬT

### NGHIÊN CỨU VÀ ỨNG DỤNG XAI ĐỂ GIẢI THÍCH CẢNH BÁO TRONG PHÁT HIỆN XÂM NHẬP MẠNG

- Tác giả: Thạch Tuấn Cường
- Chuyên ngành: Hệ thống thông tin · Mã số: 8.48.01.04
- Lớp: M25CQHT01-B
- Định hướng: Ứng dụng
- Người hướng dẫn khoa học: TS. Quản Trọng Thế; TS. Trịnh Ngọc Trúc
- Hà Nội — 2027

---

## Lời cam đoan — mẫu chờ tác giả kiểm tra và ký

**Bản mẫu chưa ký. Chỉ đưa vào hồ sơ chính thức sau khi tác giả tự xác nhận từng nội dung và ký tên.**

Tôi cam đoan đây là công trình nghiên cứu của riêng tôi, được thực hiện dưới sự hướng dẫn khoa học đã ghi ở trang bìa. Các nguồn tài liệu, dữ liệu, phương pháp và giới hạn nghiên cứu được nêu trong đề án; các kết quả thực nghiệm được trình bày theo receipts và phạm vi của từng phép đo.

Hà Nội, ngày …… tháng …… năm ……

**Tác giả**

(Ký và ghi rõ họ tên — hiện để trống)

---

**Bản review nghiên cứu, chưa phải bản nộp chính thức.** PDF review đã được
dàn theo Appendix VII của Quyết định 550/QĐ-HV, có bìa ngoài nền xanh nhạt, khung viền và phụ bìa review dựa trên thông tin
đề cương gốc cùng bố cục đề án PTIT năm 2026 đã bảo vệ.
Logo được lấy từ trang nhận diện thương hiệu trên website chính thức PTIT;
trường chưa cung cấp mẫu bìa trong inventory bàn giao. Có trang cam đoan chưa ký,
mục lục và danh mục được sinh từ nội dung, cùng trích yếu riêng 3–5 trang.
Tác giả cần kiểm tra bìa theo mẫu chính thức, xác nhận/ký cam đoan; hồ sơ xác nhận
theo thủ tục bảo vệ và rà soát học thuật của GVHD vẫn còn thiếu.

**Cập nhật bằng chứng và transfer ngoài miền (20/12/2026):** năm model LightGBM CICIDS-2017
E1 đóng băng được đánh giá trên CTU-IDSEVAL-6 v1. Trên 762 benign và 12.264
malicious flow ghép được (8,33% dòng CFM), FPR trung bình 0,63%, FNR 85,27%
(SD seed 7,83 pp). AUC gộp 0,871 không phản ánh độ không đồng nhất giữa
capture; malware-1 đạt 0,008. Vì source extractor CICIDS không được pin và join
coverage thấp, đây là diagnostic cross-extractor, không phải ước lượng
confirmatory. Chi tiết tại [report và receipts](ctu-idseval6-stage1-transfer.md).

MedBIoT Mirai lock bổ sung hai capture single-class được trích lại bằng
CICFlowMeter 4.0: benign FPR 20,35% ± 44,36 pp và Mirai C&C FNR 29,32% ± 0,26
pp; seed 43 báo nhầm 99,70% benign rows. Nhãn publisher gắn theo capture nên
đây không phải flow-level adjudication. PSI hậu kiểm với bins fit trên
CICIDS `X_train` cho thấy PSI lớn nhất 18,00 (`Init_Win_bytes_backward`)
benign và 9,53 (`Subflow Fwd Bytes`) attack; đây là mô tả đơn biến, không
chứng minh nguyên nhân. [Report/receipts](e6-medbiot-mirai-lock-transfer.md).

**Trạng thái:** Bản thảo nghiên cứu để rà soát, chưa phải bản nộp chính thức  
**Ngày chốt bằng chứng thực nghiệm:** 20/12/2026

> Bản thảo này tổng hợp source và artifacts hiện có trong repository. Mọi kết luận áp dụng theo đúng dataset version, feature schema, split, support và protocol ở từng thí nghiệm. Không diễn giải kết quả exploratory thành nghiệm thu capture độc lập hoặc hiệu quả production. Cần người hướng dẫn rà soát nội dung học thuật, tài liệu tham khảo và thể thức trước khi nộp.

## Danh mục từ viết tắt

- **AUC** — diện tích dưới đường cong ROC.
- **CFM** — CICFlowMeter.
- **E1–E6** — các thực nghiệm được đánh số trong kế hoạch nghiên cứu.
- **FNR** — tỷ lệ bỏ sót tấn công trong số mẫu tấn công thật.
- **FPR** — tỷ lệ cảnh báo nhầm trong số mẫu bình thường thật.
- **IDS / NIDS** — hệ thống phát hiện xâm nhập / hệ thống phát hiện xâm nhập mạng.
- **LIME** — giải thích cục bộ dễ diễn giải, độc lập với mô hình.
- **MAE** — sai số tuyệt đối trung bình.
- **RQ1–RQ5** — các câu hỏi nghiên cứu được đánh số.
- **SHAP** — Shapley Additive Explanations.
- **SLA** — thỏa thuận mức dịch vụ.
- **SMOTE** — kỹ thuật tăng mẫu lớp thiểu số tổng hợp.
- **SOC** — trung tâm điều hành an ninh mạng.
- **XAI** — trí tuệ nhân tạo có khả năng giải thích.

## Tóm tắt

Đề án nghiên cứu pipeline phát hiện xâm nhập mạng có giải thích theo kiến trúc hai giai đoạn. LightGBM Stage 1 phân loại Normal/Attack với ngưỡng chọn trên validation theo ngân sách FPR; TabNet Stage 2 phân loại loại tấn công trên các mẫu attack đi qua gate. Stage 2 được so sánh giữa không resample, SMOTE, k-Means SMOTE và một số baseline [38–40]. Khối XAI dùng TreeSHAP, LIME và TabNet masks [3, 4, 38]; đánh giá coverage, fidelity, agreement, stability và runtime.

Ma trận chính gồm 105 lượt E1 (7 mô hình × 3 nguồn × 5 seed), 40 lượt E2 và 40 lượt E3 trong scope NSL-KDD/CICIDS-2017. SIMARGL chính là archive public RoEduNet-SIMARGL2021 v1 `LABEL`, còn SIMARGL2022 v1 `ALERT` được báo riêng. Kết quả không chứng minh hai tầng hoặc k-Means SMOTE vượt trội ổn định: LightGBM một tầng có macro-F1 E3 cao hơn các đối chứng hai tầng ở các split đã chạy. Threshold đạt ngân sách validation không bảo đảm FPR test hay miền khác. E5 tạo được explanation cho alert qua gate trong census đã đo; E6 cho fidelity LIME trái chiều và sensitivity theo phép thay feature. SHAP additivity không đồng nghĩa với faithful explanation.

Transfer CICIDS E1 frozen sang CTU-IDSEVAL-6 v1 bổ sung score-blind diagnostic trên sáu capture: join giữ 8,33% dòng CFM, FNR là 85,27% ± 7,83 pp và malware-1 AUC 0,008. Kết quả này cho thấy suy giảm operating point ở phần dữ liệu ghép được, nhưng coverage và nhãn publisher giới hạn mức suy rộng.

Phép chuyển miền exploratory bổ sung trên CUPID Human-Labeled.csv gồm 247.382 dòng (191.813 Normal, 55.569 Attack), dùng nguyên năm CICIDS E1 LightGBM, transform và validation thresholds: mean FNR **89,85% ± 7,00 pp**, FPR **7,79% ± 0,45 pp**, ROC-AUC **0,6716 ± 0,0496**. CSV không có capture/session key, nhãn chưa adjudicate độc lập, và tài liệu publisher không pin CICFlowMeter version; kết quả không vào mẫu số E1 [44, 45].

CLI offline train/package/load/detect/explain/report có thể chạy trên Docker CPU cho NSL-KDD, CICIDS-2017 và SIMARGL Stage 1. Clean-room rerun từ source ZIP commit `0b4f412`, bundle mới và NSL-KDD seed 42 cho mixed **4 dòng/2 alert/2 explanation** và clear **2 dòng/0 alert/0 Stage 2**; trên 22.544 test rows FPR/FNR là **8,444%/17,619%**, macro-F1 hai tầng **0,62549** ([receipt](results/core-nsl-cleanroom-20261220.json)). Full packet suite trên code commit `a6226b0` đạt **473 passed, 0 skipped, 19 warnings trong 98,81 giây**. Sau khi refresh receipt current-head, package-focused suite đạt **4 passed trong 6,55 giây**; full suite trên đúng source ZIP commit `6aa95f1` đạt **472 passed, 1 skipped, 19 warnings trong 101,89 giây**. Lượt skip cần artifact SIMARGL local-only bị loại khỏi source ZIP. Các số này kiểm phần mềm, không đại diện chất lượng mô hình ([receipt full checkout](results/test-suite-20261221-current-head.md), [receipt package](results/test-suite-20261221-a6226b0.md)). Đây là bằng chứng hồi quy phần mềm, không phải chất lượng nghiên cứu. IoMT v4 chấm 1.984.969 eligible flow rows trên mười capture nhưng chỉ có alert fractions; không có nhãn per-flow để tính FPR/FNR. Các transfer ra CICIDS2018 và nguồn ngoài miền cho thấy recall suy giảm đáng kể. CTU-IDSEVAL-6 cung cấp diagnostic mới trên sáu capture, nhưng join chỉ giữ 8,33% CFM rows, extractor nguồn chưa pin, và publisher labels chưa adjudicate độc lập; do đó chưa đủ làm holdout xác nhận generalization ổn định. Cũng chưa có packet-level labels adjudicated độc lập, đánh giá SOC hoặc SLA live; vì vậy chưa thể kết luận mô hình sẵn sàng production.

**Từ khóa:** IDS; XAI; LightGBM; TabNet; SHAP; LIME; mất cân bằng dữ liệu; chuyển miền.

---

## MỞ ĐẦU

### Lý do chọn đề tài

Hệ thống phát hiện xâm nhập dựa trên học máy có thể nhận diện các mẫu lưu lượng phức tạp, nhưng đầu ra của mô hình thường khó kiểm tra trực tiếp. Với một cảnh báo, người vận hành cần biết mô hình đã dựa vào tín hiệu nào và mức độ tin cậy của lời giải thích đó. Bài toán càng khó khi dữ liệu mất cân bằng, tấn công hiếm có ít mẫu, còn ngưỡng chọn trên validation có thể không giữ nguyên tỷ lệ báo giả khi đổi tập kiểm tra hoặc nguồn dữ liệu. Vì vậy, đánh giá một hệ thống IDS có giải thích cần xét đồng thời hiệu năng phát hiện, phân loại, chất lượng lời giải thích và giới hạn chuyển miền.

### Mục tiêu và câu hỏi nghiên cứu

Đề án xây dựng và đánh giá pipeline offline hai giai đoạn: LightGBM làm cổng Normal/Attack, sau đó TabNet phân loại loại tấn công trên các mẫu được chuyển tiếp. TreeSHAP, LIME và TabNet attention masks được dùng để giải thích đầu ra theo đúng vai trò của từng phương pháp. Nghiên cứu kiểm tra các câu hỏi sau:

- **RQ1:** Hai giai đoạn có giảm bỏ sót tấn công hiếm so với mô hình một tầng không?
- **RQ2:** k-Means SMOTE có cải thiện TabNet so với không resample hoặc SMOTE không?
- **RQ3:** Alert qua gate có thể được giải thích với chi phí thời gian phù hợp không?
- **RQ4:** SHAP, LIME và TabNet masks có fidelity, agreement, stability ra sao?
- **RQ5:** Top features có trùng với các bảng theo attack type của XAI-IDS (2024) không?

### Phạm vi và phương pháp

Thực nghiệm chính dùng NSL-KDD, CICIDS-2017 và archive RoEduNet-SIMARGL2021 public v1 với nhãn `LABEL`; SIMARGL2022 v1 `ALERT` được báo cáo riêng. Theo phạm vi thiết kế, Stage 2 được đánh giá trên NSL-KDD và CICIDS-2017, còn SIMARGL dùng cho Stage 1 và giải thích cảnh báo. Các lựa chọn mô hình và ngưỡng được tách khỏi test; kết quả báo theo lớp, support và seed khi phù hợp. Các phép transfer bổ sung được ghi riêng khi có khác biệt về extractor, coverage, provenance hoặc mức xác nhận nhãn. Đầu vào ứng dụng là flow-feature CSV; đề án chưa đánh giá thu nhận PCAP trực tiếp hay SLA live.

### Bố cục đề án

Chương 1 trình bày cơ sở, công trình liên quan, mục tiêu và ranh giới nghiên cứu. Chương 2 mô tả kiến trúc, dữ liệu, split, mô hình, khối XAI và quy trình tái lập. Chương 3 báo cáo kết quả thực nghiệm, kiểm thử phần mềm và các giới hạn hiệu lực. Phần kết luận tổng hợp câu trả lời cho câu hỏi nghiên cứu và nêu hướng cần xác nhận tiếp.

## Chương 1. Cơ sở và vấn đề nghiên cứu

### 1.1. Bối cảnh và vấn đề

Hệ thống phát hiện xâm nhập mạng (NIDS) giám sát lưu lượng để nhận ra hoạt động bất thường hoặc tấn công. Hệ thống dựa trên chữ ký có hiệu quả với mẫu đã biết nhưng khó bao quát biến thể mới. Học máy và học sâu học quy luật từ dữ liệu, song các quyết định của mô hình phức tạp thường khó giải thích cho chuyên viên phân tích. Trong vận hành SOC, thiếu căn cứ có thể làm tăng chi phí kiểm tra cảnh báo và giảm khả năng kiểm chứng.

Dữ liệu IDS thường mất cân bằng; một số lớp tấn công hiếm có support thấp. Accuracy tổng thể không cho biết mô hình bỏ sót các lớp này ra sao. Đồng thời, threshold tối ưu trên validation có thể không giữ cùng FPR trên test hoặc nguồn khác. Do đó, đề án báo cáo FPR, FNR, recall, F1, AUC, support theo lớp và các phép đánh giá ngoài miền riêng biệt.

### 1.2. XAI và IDS

SHAP phân bổ đóng góp đặc trưng theo giá trị Shapley; TreeSHAP tính hiệu quả cho mô hình cây. LIME xấp xỉ hành vi cục bộ bằng mô hình dễ diễn giải. TabNet tạo attention masks qua các bước quyết định, nhưng mask không mặc nhiên là quan hệ nhân quả. Các phương pháp này trả lời câu hỏi khác nhau và không thể thay thế lẫn nhau.

Đề án phân biệt tính cộng đúng/additivity, fidelity với đầu ra mô hình, agreement giữa phương pháp, stability dưới thay đổi seed/đầu vào và runtime. Thay đặc trưng bằng median/mode chỉ đo độ nhạy score theo một intervention. Nếu thao tác tạo flow không hợp lệ, kết quả không chứng minh operational faithfulness.

### 1.3. Công trình liên quan

Arreche, Guntur và Abdallah đề xuất framework XAI-IDS đầu-cuối trên CICIDS-2017, NSL-KDD và RoEduNet-SIMARGL2021, so sánh bảy mô hình, giải thích SHAP/LIME cục bộ và toàn cục, và phân tích đặc trưng theo mô hình/lớp [1]. Bài báo mô tả split 70/30, 15-feature và all-feature setups; không dùng kiến trúc gate hai tầng. Tác giả cũng nêu Destination Port và TCP window features là các đặc trưng có nguy cơ bias/contamination, đồng thời đề xuất đánh giá human-in-the-loop như hướng tiếp theo. Đây là cơ sở cho baseline và đối chiếu feature, không phải protocol của nghiên cứu hiện tại: dataset version, split, cấu hình và cách nhóm feature khác nhau.

Mahmoud và cộng sự giới thiệu XI2S-IDS với LightGBM nhị phân và bộ phân loại đa lớp trên attack records, resampling và SHAP [2]. Bài báo dùng CICIDS2017/UNSW-NB15, chọn LightGBM sau so sánh tám bộ phân loại nhị phân, và dùng BiLSTM (cùng cấu hình CNN-BiLSTM đối chứng) cho Stage 2 với/không SMOTE. Đề án kế thừa cách tách gate và nhận dạng attack nhưng dùng TabNet, k-Means SMOTE và ba nguồn dữ liệu đã chốt. XI2S-IDS chọn binary LightGBM với FNR 0,0004 CICIDS2017 và 0,019 UNSW-NB15; đây là số của bài báo trên protocol riêng, không dùng làm baseline đo trực tiếp với repo. Bài báo mô tả preprocessing rồi split 80/20 cho binary; phần văn bản không đủ chi tiết để xác minh scaler fit partition, nên không suy diễn có/không leakage. Tác giả cũng ghi nhận live testing là việc tiếp theo. SHAP và LIME lần lượt dựa trên phân bổ Shapley và surrogate cục bộ [3, 4]; k-Means SMOTE sử dụng cấu trúc cụm để oversampling lớp thiểu số [5].

### 1.4. Mục tiêu và câu hỏi nghiên cứu

Mục tiêu là xây dựng pipeline hai giai đoạn có khả năng giải thích, đánh giá hiệu quả và giới hạn bằng protocol có provenance và split rõ ràng.

- **RQ1:** Hai giai đoạn có giảm bỏ sót tấn công hiếm so với mô hình một tầng không?
- **RQ2:** k-Means SMOTE có cải thiện TabNet so với không resample hoặc SMOTE không?
- **RQ3:** Alert qua gate có thể được giải thích với chi phí thời gian phù hợp không?
- **RQ4:** SHAP, LIME và TabNet masks có fidelity, agreement, stability ra sao?
- **RQ5:** Top features có trùng với các bảng theo attack type của XAI-IDS (2024) không?

Phạm vi chính gồm NSL-KDD [42], CICIDS-2017 [43] và RoEduNet-SIMARGL2021 public v1 `LABEL` [41]. CUPID Human-Labeled là phép transfer bổ sung, không đổi mẫu số chính [44, 45]. SIMARGL2021 `LABEL` không phải sensor CSV `ALERT`; SIMARGL2022 `ALERT` được báo riêng. Theo thiết kế gốc, SIMARGL chỉ dùng cho Stage 1 và giải thích alert; Stage 2 tập trung NSL/CICIDS. Nội dung LLM đã bị loại khỏi đề cương trong báo cáo giải trình chỉnh sửa, nên đề án dùng XAI tiêu chuẩn, không sinh diễn giải bằng LLM.

### 1.5. Đóng góp và ranh giới

Đề án cung cấp pipeline offline có thể chạy lại, ma trận E1–E6 kèm receipts, báo cáo theo lớp và các kết quả bất lợi/giới hạn. Framework có CLI detect-and-explain và công cụ tổng hợp nghiên cứu. Không tuyên bố hai tầng thắng baseline một tầng, không khẳng định generalization ổn định qua capture, và không xem đây là NIDS live [22].

## Chương 2. Thiết kế hệ thống và phương pháp

### 2.1. Kiến trúc

Đầu vào Core là CSV chứa flow features đã trích xuất. Bundle lưu schema, preprocessing đã fit, model, threshold và metadata. Stage 1 LightGBM [40] quyết định Normal/Attack; alert chuyển sang Stage 2 TabNet [38] để gán loại tấn công. Pipeline tạo prediction, score, cờ review tùy chọn và explanation payload; báo cáo có thể xuất JSON/HTML. Hiện đây là flow-feature offline, chưa có bằng chứng thu nhận PCAP trực tiếp hoặc SLA live.

Do lỗi Stage 1 truyền sang toàn bộ hệ thống, báo cáo Stage 2 oracle (nhận true attack rows) tách biệt với end-to-end. Một mẫu bị gate bỏ không thể được phục hồi ở Stage 2.

### 2.2. Dữ liệu, split và chống leakage

Các thí nghiệm dùng prepared split và protocol có hash/provenance trong repo. Threshold/tuning chỉ dùng train/validation; test dùng cho báo cáo cuối. Encoder, scaler, resampler và model fit theo train partition. SMOTE/k-Means SMOTE chỉ áp dụng trên Stage 2 training rows. Validation/test và mẫu giải thích là dữ liệu thật; background SHAP lấy từ training records thật.

Cấu hình chính của toàn đề án (Core, E2–E6) dùng siêu tham số TabNet cố định và k-Means SMOTE 100 cụm, k = 2. Siêu tham số chỉ được tìm kiếm trong một thí nghiệm bổ sung: 24 cấu hình TabNet và 6 cấu hình k-Means SMOTE cho mỗi bộ NSL-KDD và CICIDS-2017, chọn theo macro-F1 trên validation của seed 42, không đọc test [46]. Kết quả E2/E3 với cấu hình đã chọn được báo riêng ở mục 3.3 và không thay thế bảng chính.

SIMARGL E1 grouped-vector giữ vector feature trùng cùng partition và giữ các nhóm có nhãn mâu thuẫn cùng partition. Cách này thay kết quả cũ đã curation dựa trên nhãn toàn archive trước khi split. Tuy vậy, grouped-vector vẫn là random split theo vector/hash, không phải holdout capture/session. Strict-forward chỉ có 39 vector attack mới, toàn Port Scanning; các phép part-2 file/date và SIMARGL2022 được báo riêng vì provenance hoặc class support chưa đủ để gọi là independent capture test [6–9].

### 2.3. Stage 1

E1 so sánh ADA, DNN, KNN, LightGBM, MLP, Random Forest và SVM trên 3 nguồn × 5 seed. Threshold được chọn trên validation theo ngân sách FPR của protocol và khóa trước test. Metrics gồm confusion matrix, FPR, FNR, precision, recall, F1, ROC-AUC, train/inference time và support. Ngân sách validation không được diễn giải thành deployment guarantee.

### 2.4. Stage 2

TabNet [38] được train trên attack-only data. Các recipe gồm không resample, SMOTE [39], k-Means SMOTE [5], với LightGBM attack-only và single-stage models làm đối chứng. Oversampling chỉ dùng train. Báo cáo oracle và end-to-end riêng; per-class metrics kèm support. Lớp không có support được đánh dấu unavailable, không gán metric giả.

### 2.5. XAI và đánh giá

TreeSHAP giải thích Stage 1; LIME tạo giải thích cục bộ; TabNet masks mô tả phân bổ đặc trưng của Stage 2 [38]. E5 đo coverage alert, xếp hạng feature, output theo lớp và latency. E6 đo fidelity, agreement, stability, feature deletion và runtime trên anchors đã chọn theo protocol. Additivity là kiểm tra số học; deletion/donor tests là score sensitivity, chưa phải nhân quả. Cần đọc MAE so với baseline, support, seed variation và giới hạn neighborhood.

FNR = FN/(FN+TP), FPR = FP/(FP+TN). Kết quả nhiều seed báo mean ± SD và vẫn giữ receipt từng seed. Duplicate vectors có thể khiến row-weighted và unique-pair rate khác nhau; cả hai được nêu nếu có. Transfer report ghi dataset version, feature schema, source/target, support, threshold, label join và trạng thái exploratory.

### 2.6. Tái lập và môi trường

CPU jobs chạy trong Docker với Python/dependencies và giới hạn CPU/RAM được ghi trong runbook. TabNet workloads dùng Colab GPU khi thích hợp, artifacts tải về kiểm hash. TabNet checkpoint hỗ trợ resume theo epoch, lưu optimizer/RNG/early stopping; parity được kiểm bằng ngắt sau hai epoch so với lượt liền mạch. Core có resume tại ranh giới stage. GitHub giữ code/docs/aggregate, không giữ raw data hoặc row-level result. ZIP bàn giao có inventory, CRC và SHA-256 [10–12].

## Chương 3. Thực nghiệm, kết quả và thảo luận

### 3.1. Ma trận thực nghiệm

E1 chính đủ 105/105 lượt (7 × 3 × 5). E2 đủ 40 lượt; E3 đủ 40 lượt trong scope đã quy định. P0 hiện tại có 70 NSL/CICIDS runs và 35 SIMARGL grouped-vector runs verifier-checked. P0 SIMARGL lịch sử bị thay trong kết luận chính do leakage curation. Chi tiết per-seed/per-class/confusion/provenance nằm trong [P0](p0-current-rerun.md), [E1 NSL](e1-nsl-full.md), [E1 CICIDS](e1-cic-uncapped.md), [E1 SIMARGL](simargl-public-grouped-vector.md), [E2](e2-matched-results.md) và [E3](e3-matched-results.md).

### 3.2. E1 và khả năng chuyển miền

Trên NSL-KDD, LightGBM tại threshold chọn từ validation có FPR test 8,44%, FNR 17,62%. Trên CICIDS row split, 13/35 model-seed runs vượt 1% FPR ở test; LightGBM mean FPR 1,0281%, FNR 0,0078%. Như vậy, threshold validation không bảo đảm cùng FPR ở test.

SIMARGL2021 public `LABEL` grouped-vector có test support 380.959 feature/label pairs (345.102 Normal, 35.442 DoS, 415 Port Scanning). LightGBM mean FPR 0,9821% ± 0,0172%, FNR 0,01394% ± 0,00592% trên random split này. Strict capture-forward có 39 attack vector mới, toàn Port Scanning; 30/39 bị bỏ sót. Part-2 file/date holdout có DoS và Normal, nhưng FNR source-row-weighted 46,6280%, distinct-pair 23,8700%; không có session ID/PCAP provenance đủ xác nhận capture independence. SIMARGL2022 capture-day có 14 Port Scanning test, không DoS ở validation/test; báo riêng, không cộng mẫu số SIMARGL2021 [7–9].

Bổ sung phép chuyển phiên bản hậu kiểm dùng Core Stage 1 SIMARGL2021 public `LABEL` với scaler, encoder và threshold nguồn giữ nguyên trên 30.148.258 dòng SIMARGL2022 v1 `ALERT`: FPR 29,27%, FNR 60,64%, ROC-AUC 0,6840; toàn bộ 6.425.161 DoS bị bỏ sót, còn Port Scanning recall 99,998%. Archive 2022 đã được dùng trong các phép E1/Core trước đó, nên kết quả này mô tả chuyển miền theo phiên bản sensor, không phải holdout confirmatory và không thay mẫu số E1 [8].

CTU-IDSEVAL-6 v1 bổ sung sáu capture external, nhưng source CICIDS extractor không được pin nên đây là cross-extractor diagnostic. Score-blind join giữ 15.238/182.931 CFM rows (8,33%), gồm 762 Normal, 12.264 Attack và 2.212 Background loại khỏi binary metrics. Năm model seed có FPR 0,63% ± 0,06 pp và FNR 85,27% ± 7,83 pp tại threshold E1 giữ nguyên. AUC gộp 0,871 che khác biệt capture; malware-1 AUC chỉ 0,008, trong khi malware-2 0,734. Ba port-scan capture có lần lượt 5, 2 và 84 joined attack rows, không có benign nên không tính within-capture AUC. Vì coverage thấp/không đồng đều và nhãn publisher chưa adjudicate độc lập, kết quả cho thấy operating point chuyển miền yếu trên phần ghép được nhưng không phải holdout confirmatory [36]. Bảng per-seed, confusion counts và biểu đồ FNR theo capture đi kèm trong receipt package.

CUPID Human-Labeled.csv là một transfer bổ sung ngoài mẫu số E1. Năm CICIDS E1 LightGBM/threshold giữ nguyên cho FNR **89,85% ± 7,00 pp**, FPR **7,79% ± 0,45 pp** và AUC **0,6716 ± 0,0496** trên 247.382 rows. Gate preflight ban đầu dừng do giả định sai rằng tất cả row từ hai tester IP phải là Attack; không model nào được nạp lúc đó. Notebook publisher tách nhãn benign surfing khỏi DVWA attack trước khi nối bảng, nên gate được sửa trước scoring để giữ nguyên labels publisher. CSV không giữ capture/session key, exact CICFlowMeter version chưa xác minh, và label chưa adjudicate độc lập; đây là exploratory row-level transfer, không phải capture-level holdout [44, 45]. Xem [protocol, amendment, per-seed metrics và preflight receipt](cupid-human-stage1-transfer-20261220.md).

**Bảng 3.1. LightGBM Stage 1 trên primary E1 (mean ± SD qua năm seed)**

| Bộ dữ liệu / split | FPR test | FNR test |
|---|---:|---:|
| NSL-KDD, KDDTest+ | 8,44% ± 0,00% | 17,62% ± 0,00% |
| CICIDS-2017, row split | 1,0281% ± 0,0192% | 0,0078% ± 0,0036% |
| SIMARGL2021 public `LABEL`, grouped-vector | 0,982% ± 0,017% | 0,014% ± 0,006% |

Threshold được chọn trên validation với ngân sách FPR 1%; đây là độ biến thiên seed trên cùng split, không phải độ bất định giữa các capture. Riêng SIMARGL grouped-vector là random vector split, không phải capture/session holdout [7–9].

![Mean test FPR/FNR của bảy mô hình E1 trên ba benchmark](results/e1-primary-test-fpr-fnr-20261219.png)

*Hình 3.1. Mean test FPR và FNR qua năm seed; mỗi benchmark dùng trục độc lập. Giá trị mean ± SD đầy đủ nằm trong [CSV tổng hợp E1](results/e1-primary-test-summary-20261219.csv).*

MedBIoT Mirai lock là phép transfer single-class hậu kiểm khác, đã khóa cặp capture cùng thiết bị trước scoring. Trên 43.685 benign rows, năm seed cho FPR 20,35% ± 44,36 pp; seed 43 có FPR 99,70%, các seed còn lại 0,42–0,59%. Trên 382 Mirai C&C rows, FNR là 29,32% ± 0,26 pp. Do mỗi file có một capture-level class label, không gộp confusion matrix/AUC và không xem các flow là nhãn đã adjudicate độc lập. PSI sau scoring so sánh phân phối CICIDS source-train với target đã source-scale: `Init_Win_bytes_backward` có PSI 18,00 ở benign, `Subflow Fwd Bytes` PSI 9,53 ở attack. Kết quả đơn biến hậu nghiệm không xác định nguyên nhân sai báo seed và không vào denominator E1/E6 [37].

CICIDS2017→CICIDS2018 two-stage transfer trên 63.195.145 rows/10 archive members có Stage 1 FNR 80,24% ± 8,95 điểm phần trăm, FPR 8,01% ± 2,03 điểm; Stage 2 accuracy có điều kiện 29,32% ± 12,57; end-to-end macro-F1 0,2778 ± 0,0797. Target archive đã được dùng trong một transfer nhị phân trước đó; đây là post-hoc exploratory. TRUST Lab, CIC-ToN-IoT và CIC-UNSW transfers cũng cho FNR cao. Những kết quả này là bằng chứng âm tính về chuyển miền, không nên sửa threshold hồi tưởng để biến chúng thành kết quả tốt [13–17].

### 3.3. E2, E3 và review policy

E2 macro-F1 của TabNet+k-Means SMOTE là 0,5845 ± 0,0938 NSL và 0,7124 ± 0,0668 CICIDS, đều thấp hơn TabNet không resample (0,6115 ± 0,0240 và 0,7345 ± 0,1030); TabNet+SMOTE trên CICIDS đạt 0,7532 ± 0,1225. NSL U2R recall là 50,45% với k-Means SMOTE, 47,76% với SMOTE thường và 13,73% khi không resample, nhưng support test chỉ là 67. LightGBM attack-only đạt 0,7000 NSL và 0,9815 CICIDS macro-F1 [18, 19]. Không có recipe thắng ổn định trên mọi data/class. Các số TabNet của E2–E4 lấy từ lượt chạy ngày 22/12/2026; lượt 09/12/2026 cho số TabNet khác và không tái lập được trong môi trường hiện tại [49].

E3 macro-F1 end-to-end: hai tầng + TabNet 0,6167 NSL/0,5406 CICIDS; hai tầng + LightGBM attack-only 0,6753/0,6000; LightGBM một tầng 0,7106/0,6447. Kiến trúc hai tầng tách nhiệm vụ nhưng chưa cho thấy cải thiện tổng thể ở các split đã đo. Review flag có thể được bật/tắt mà không đổi score, label hay alert ID; lợi ích SOC chưa được rating độc lập [20, 21].

**Bảng 3.2. Macro-F1 end-to-end E3 trên cùng split/seed**

| Bộ dữ liệu | Hai tầng + TabNet | Hai tầng + LightGBM attack-only | LightGBM một tầng |
|---|---:|---:|---:|
| NSL-KDD | 0,6167 | 0,6753 | 0,7106 |
| CICIDS-2017 | 0,5406 | 0,6000 | 0,6447 |

**Thí nghiệm bổ sung với siêu tham số chọn trên validation.** E2 và E3 được chạy lại trên cùng split, năm seed và cùng ngân sách cập nhật, dùng cấu hình chọn theo mục 2.2 [47].

**Bảng 3.2a. Macro-F1 test trước và sau khi chọn siêu tham số (mean ± SD, 5 seed)**

| Bộ dữ liệu | Phép đo | Cấu hình chính | Siêu tham số đã chọn |
|---|---|---:|---:|
| NSL-KDD | E2, không resample | 0,6115 ± 0,0240 | 0,5822 ± 0,0573 |
| NSL-KDD | E2, SMOTE | 0,5732 ± 0,0515 | 0,5632 ± 0,0343 |
| NSL-KDD | E2, k-Means SMOTE | 0,5845 ± 0,0938 | 0,6046 ± 0,0522 |
| NSL-KDD | E3, hai tầng + TabNet | 0,6167 ± 0,0541 | 0,6392 ± 0,0328 |
| CICIDS-2017 | E2, không resample | 0,7345 ± 0,1030 | 0,6524 ± 0,0904 |
| CICIDS-2017 | E2, SMOTE | 0,7532 ± 0,1225 | 0,7726 ± 0,0734 |
| CICIDS-2017 | E2, k-Means SMOTE | 0,7124 ± 0,0668 | 0,7158 ± 0,1021 |
| CICIDS-2017 | E3, hai tầng + TabNet | 0,5406 ± 0,0356 | 0,5563 ± 0,0710 |

Các mức tăng đều nhỏ hơn độ lệch chuẩn giữa seed của ít nhất một trong hai cấu hình; ba phép đo giảm, rõ nhất là CICIDS không resample (0,7345 xuống 0,6524). Vì vậy thí nghiệm này không đủ cơ sở để kết luận việc chọn siêu tham số cải thiện kiến trúc. Thứ hạng chính cũng không đổi: LightGBM một tầng (0,7106 NSL-KDD; 0,6447 CICIDS-2017) vẫn cao hơn hai tầng dùng TabNet. Đề án giữ cấu hình chính cho Core và E2–E6 để mọi thí nghiệm XAI mô tả cùng một mô hình; bảng 3.2a đóng vai trò kiểm tra độ nhạy. Việc tìm kiếm chỉ dùng một seed, chọn TabNet trước rồi mới chọn bộ lấy mẫu, và không đổi `gamma` hay `virtual_batch_size`.

Các giá trị là mean qua năm seed; macro-F1 không làm mất đi lỗi gate: Stage 2 không thể khôi phục attack đã bị Stage 1 bỏ sót. Per-class/support và E2 oracle nằm trong [bảng E2](e2-matched-results.md) và [bảng E3](e3-matched-results.md).

### 3.4. E5 và hiệu năng

Stage 1 TreeSHAP/LIME census giải thích 382.190 alert qua gate trong scope ba nguồn/năm seed; SIMARGL grouped-vector Stage 1 LIME có coverage 196.207/196.207. Stage 2 masks/LIME trên NSL/CICIDS giải thích 185.983 alerts. KernelSHAP TabNet census có 56.960 NSL và 129.023 CICIDS alert; dùng 256 masks/alert tại seed 42, p50 latency khoảng 73,5–79,2 ms và p95 112,2–119,4 ms trên T4. Stage 1 LIME mean latency: 56,06 ms NSL, 27,41 ms CICIDS, 20,17 ms SIMARGL; mean R² lần lượt 0,2590, 0,1188, 0,1854. Coverage cho biết lời giải thích được tạo, không cho biết lời giải thích có đúng hay bao phủ attack bị gate bỏ sót [26–29].

**Bảng 3.3. Coverage và chỉ số Stage 1 LIME qua năm seed**

| Nguồn | Alert được giải thích | Mean R² | Mean latency |
|---|---:|---:|---:|
| NSL-KDD | 56.960 | 0,2590 | 56,06 ms |
| CICIDS-2017 | 129.023 | 0,1188 | 27,41 ms |
| SIMARGL2021 grouped-vector | 196.207 | 0,1854 | 20,17 ms |

R² là fidelity proxy trên các mẫu đã chọn, không phải tỷ lệ lời giải thích đúng. Kết quả theo lớp, seed, additivity và latency quantile nằm trong [E5 Stage 1 LIME census](e5-stage1-lime-full-census.md).

Core CLI chạy detect-and-explain từ bundle trên Docker CPU. Benchmark SIMARGL 249.293 rows đo transform+score p50/p95 0,374/0,419 giây; CLI cap hai TreeSHAP explanations hết 8,03 giây. Diagnostic CTU bổ sung đo model-only LightGBM inference trên 15.238 joined rows: 0,048–0,099 giây, khoảng 131.642–271.026 rows/s qua năm model seed; phép đo không gồm join, feature scaling hay XAI. Đây là batch throughput offline, không phải end-to-end latency/SLA live [23–25, 36]. XAI đồng thời giảm detect-only throughput khoảng 17% trong benchmark được báo [23–25].

### 3.5. E6 và chất lượng lời giải thích

Real-neighbor LIME Stage 1 MAE/baseline hằng lần lượt là 0,2436/0,4002 NSL, 0,6304/0,2123 CICIDS và 0,640/0,075 SIMARGL grouped-vector. LIME vượt baseline ở NSL nhưng kém ở CICIDS/SIMARGL; Stage 2 LIME cũng kém baseline aggregate trên NSL/CICIDS [30–32]. Không có fidelity tốt đồng đều.

**Bảng 3.4. E6 Stage 1 LIME real-neighbor fidelity và feature-deletion sensitivity**

| Nguồn | LIME MAE | Baseline hằng MAE | Top-5 score-change trừ random |
|---|---:|---:|---:|
| NSL-KDD | 0,2436 | 0,4002 | +0,219 |
| CICIDS-2017 | 0,6304 | 0,2123 | +0,070 |
| SIMARGL2021 grouped-vector | 0,640 | 0,075 | +0,224 |

Deletion là mean qua năm seed; median/mode replacement có thể sinh flow lai. Vì vậy cột cuối là sensitivity theo intervention, không chứng minh causal hoặc operational faithfulness [30–33].

Trong feature deletion, score-change top-5 trừ random dương ở các cấu hình đã đo: Stage 1 TreeSHAP/LIME là +0,347/+0,219 NSL, +0,311/+0,070 CICIDS, +0,245/+0,224 SIMARGL; Stage 2 masks/LIME là +0,450/+0,329 NSL (grouped; +0,465 standard) và +0,267/+0,377 CICIDS. Thay feature bằng median/mode có thể tạo flow lai không hợp lệ; kết quả là sensitivity theo intervention, không phải nguyên nhân/operational faithfulness [33].

IoT-23 Capture 3 packetization sensitivity khóa 20 flow mỗi lớp trước scoring; sau guard còn 19 Normal + 19 Attack. Thay segmentation giữ hash directional payload nhưng làm đổi feature CICFlowMeter; 24/190 model-flow comparisons đổi quyết định. TreeSHAP top-5 Jaccard trung bình theo seed 0,797 ± 0,027 SD; maximum additivity error 4.47e-14. Cùng 38 flows được dùng lại qua seed, publisher label-window chưa adjudicate độc lập; đây không phải holdout hay faithfulness evidence [34].

### 3.6. RQ5 và giới hạn hiệu lực

Top-5 feature name overlap với Tables 10–12 của XAI-IDS (2024) trên SIMARGL grouped-vector E5 là 3/5 Normal, 2/5 DoS, 4/5 Port Scanning; CICIDS là 1–4/5 theo lớp và NSL là 0–3/5. Bảng SIMARGL dùng E5 summary đã xác nhận bằng artifact receipt khớp E1 grouped-vector manifest; kết quả RQ5 trước đó dùng E5 legacy đã bị supersede. Đây vẫn là so sánh mô tả vì model, aggregation, schema và mẫu không được khóa giống bài gốc; không gọi là replication [1, 35]. Bài gốc cũng cảnh báo Destination Port và TCP_WIN_SCALE_IN có thể phản ánh bias trong quá trình sinh dữ liệu. Human evaluation của explanation được bài báo đề xuất cho nghiên cứu tương lai; hiện repo chưa có SOC ratings, nên overlap feature không nói lên analyst utility.

**Bảng 3.5. Top-5 feature-name overlap với Tables 10–12 của XAI-IDS (2024)**

| Nguồn | Kết quả overlap đã báo |
|---|---|
| SIMARGL2021 grouped-vector | Normal 3/5; DoS 2/5; Port Scanning 4/5 |
| CICIDS-2017 | 1–4/5 theo lớp |
| NSL-KDD | 0–3/5 theo lớp |

Đây là so sánh theo tên đặc trưng, không phải tái lập cùng model, dữ liệu, aggregation hay phương pháp của bài gốc [1, 35].

Các hạn chế chính: (i) construct validity: fidelity proxies chưa đồng nghĩa hữu ích cho analyst; (ii) internal validity: SIMARGL cũ có lỗi curation, đã loại khỏi kết luận chính; (iii) external validity: split chính chưa theo capture/session; transfer ngoài miền có recall thấp và join/extractor limitations; (iv) statistical validity: 5 seeds trên cùng test không phải 5 holdout độc lập, lớp hiếm có support nhỏ; (v) operational validity: Core nhận flow-feature CSV, chưa đánh giá packet ingest/live SLA và chưa có SOC ratings.

**Dòng trùng trong CSV gốc CICIDS-2017.** Các kết quả CICIDS-2017 theo dòng được chấm sau khi bỏ dòng trùng, trong khi CSV gốc lặp lại rất nhiều: 7.938 dòng FTP-Patator chỉ có 571 vector 15 đặc trưng khác nhau. Trên một mẫu tối đa 200 dòng mỗi nhãn với mô hình seed 42, Stage 2 gán đúng loại FTP-Patator cho 99/200 dòng lấy từ CSV gốc, so với 199/200 vector khác nhau; với DDoS là 129/200 so với 185/200. Do đó, độ chính xác theo loại tấn công trên tập đã khử trùng không suy ra được cho lưu lượng gốc. Mẫu này gồm cả dòng thuộc tập train nên chỉ là chẩn đoán, không phải kết quả holdout [48].

### 3.7. Kiểm thử phần mềm

Mốc ngày 22/12/2026: full packet suite đạt **553 passed, 0 skipped** ([receipt](results/test-suite-20261222-current-head.md)). Cùng ngày, E1–E6 được chạy lại trên Colab và đối chiếu với số đã công bố [49]. Các số bên dưới là những mốc trước đó.

Full packet suite chạy bằng `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider` trên Docker CPU, 2 threads. Trên đúng source ZIP commit `b2ef2bd`, kết quả là **472 passed, 1 skipped, 19 warnings trong 55,46 giây**; package-focused suite đạt **4/4 trong 4,58 giây**. Skip duy nhất cần prepared SIMARGL strict-forward artifact local-only, không được đóng gói. Local checkout code `be8f26b` có artifact đó và đạt **473 passed, 0 skipped, 19 warnings trong 76,87 giây**. Audit trực tiếp các đường preprocessing, threshold, Stage 2 resampling và XAI background có focused regression **50 passed, 4 warnings trong 10,42 giây**. Đây là bằng chứng phần mềm, không phải model quality, dataset independence, XAI faithfulness, SOC utility hay SLA. Xem [receipt full source suite](results/test-suite-final-source-archive-20261221.md), [receipt checkout](results/test-suite-local-checkout-final-20261221.md) và [receipt leakage audit](results/data-leakage-code-audit-20261221.md).

E2E smoke test bổ sung chạy từ source ZIP commit `3c00c34` trên bundle có sẵn của NSL-KDD, CICIDS-2017 và SIMARGL2021 public-LABEL. Mỗi nguồn xuất mixed 4 dòng/2 alert/2 explanation và clear 2 dòng/0 alert; Stage 2 được bỏ qua với clear NSL/CICIDS. Các dòng demo chỉ kích hoạt hai nhánh, không phải metric đại diện hay holdout mới. [Receipt gắn hash](results/core-three-benchmark-source-zip-e2e-20261221.json).

## Kết luận và hướng phát triển

Pipeline hai giai đoạn và framework offline đã được triển khai; các ma trận E1–E6/P0 có kết quả theo scope, receipts và report. Bằng chứng hiện có không ủng hộ khẳng định hai tầng hoặc k-Means SMOTE luôn vượt trội. Validation threshold không bảo đảm test/transfer FPR, external transfers cho thấy FNR cao, E6 fidelity trái chiều, và packetization có thể làm đổi feature/decision. XAI hữu ích cho kiểm tra quyết định mô hình trong nghiên cứu này, nhưng chưa chứng minh lời giải thích luôn faithful hoặc giúp analyst ra quyết định tốt hơn.

Để tăng mức xác nhận cần thêm capture/session có Normal và support đủ cho từng attack, feature/label bridge có provenance và ground truth được xác minh độc lập, cùng protocol khóa trước scoring. CTU-IDSEVAL-6 đã bổ sung transfer trên capture mới nhưng coverage thấp và labels chưa được adjudicate độc lập nên không đóng điều kiện này. Cần thêm packet perturbation có adjudication độc lập, thống nhất tiêu chí false-alarm/recall với bên nghiệm thu, và live-ingest benchmark nếu mở rộng mục tiêu sang triển khai. Không cộng kết quả bổ sung vào mẫu số chính.

**Kết luận nghiệm thu:** pipeline và các thí nghiệm theo scope đã chạy; generalization độc lập, structural XAI faithfulness và lợi ích SOC/production chưa được chứng minh. Bản thảo này cần được người hướng dẫn rà soát trước khi dùng làm văn bản nộp.

## Tài liệu tham khảo

1. O. Arreche, T. Guntur, and M. Abdallah, “XAI-IDS: Toward Proposing an Explainable Artificial Intelligence Framework for Enhancing Network Intrusion Detection Systems,” *Applied Sciences*, vol. 14, no. 10, 4170, 2024. [DOI: 10.3390/app14104170](https://doi.org/10.3390/app14104170). Bản PDF: [tài liệu gốc](handoff-original/XAI-IDS.pdf).
2. M. M. Mahmoud, Y. O. Youssef, and A. A. Abdel-Hamid, “XI2S-IDS: An Explainable Intelligent 2-Stage Intrusion Detection System,” *Future Internet*, vol. 17, no. 1, 25, 2025. [DOI: 10.3390/fi17010025](https://doi.org/10.3390/fi17010025). Bản PDF: [tài liệu gốc](handoff-original/XI2S-IDS.pdf).
3. S. M. Lundberg and S.-I. Lee, “A Unified Approach to Interpreting Model Predictions,” in *Advances in Neural Information Processing Systems 30*, 2017, pp. 4765–4774. [NeurIPS proceedings](https://proceedings.neurips.cc/paper_files/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html).
4. M. T. Ribeiro, S. Singh, and C. Guestrin, “‘Why Should I Trust You?’: Explaining the Predictions of Any Classifier,” in *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 2016, pp. 1135–1144. [DOI: 10.1145/2939672.2939778](https://doi.org/10.1145/2939672.2939778).
5. G. Douzas, F. Bacao, and F. Last, “Improving imbalanced learning through a heuristic oversampling method based on k-means and SMOTE,” *Information Sciences*, vol. 465, pp. 1–20, 2018. [DOI: 10.1016/j.ins.2018.06.056](https://doi.org/10.1016/j.ins.2018.06.056).
6. XAI-IDS, [experiment plan](experiment-plan.md) and [original two-stage protocol](handoff-original/TWO_STAGE_PLAN.md).
7. XAI-IDS, [SIMARGL2021 grouped-vector E1](simargl-public-grouped-vector.md) and [strict-forward evaluation](simargl-public-e1-strict-forward.md).
8. XAI-IDS, [SIMARGL part-2 holdout](simargl-public-part2-holdout.md), [SIMARGL2022 capture-day report](simargl2022-e1-capture-day.md) and [cross-version transfer](simargl-cross-version-transfer.md).
9. XAI-IDS, [data provenance and holdout audit](data-provenance-and-holdout.md).
10. XAI-IDS, [local runtime and reproducibility](local-runtime.md).
11. XAI-IDS, [Core NSL-KDD](core-nsl-reproduce.md), [CICIDS-2017](core-cicids-reproduce.md) and [SIMARGL Stage 1](core-simargl-reproduce.md) runbooks.
12. XAI-IDS, [latest full packet suite receipt](results/test-suite-20261221-current-head.md) and [handoff package](HANDOFF.md).
13. XAI-IDS, [CICIDS2018 two-stage transfer](cicids2018-two-stage-transfer.md).
14. XAI-IDS, [TRUST Lab transfer](trustlab-transfer-full.md).
15. XAI-IDS, [CIC-ToN-IoT transfer](cic-ton-transfer-full.md).
16. XAI-IDS, [CIC-UNSW-NB15 transfer](cic-unsw-transfer-full.md).
17. XAI-IDS, [final research report](final-research-report.md).
18. XAI-IDS, [E2 matched-budget results](e2-matched-results.md).
19. XAI-IDS, [E2 protocol and update-budget design](e2-matched-budget.md).
20. XAI-IDS, [E3 matched comparison](e3-matched-results.md).
21. XAI-IDS, [E3 native versus matched settings](e3-native-vs-matched.md).
22. XAI-IDS, [research results synthesis](research-results-synthesis.md).
23. XAI-IDS, [Core review policy](core-review-policy.md).
24. XAI-IDS, [Core CLI runbook](core-nsl-reproduce.md).
25. XAI-IDS, [runtime and benchmark notes](local-runtime.md).
26. XAI-IDS, [E5 Stage 1 LIME census](e5-stage1-lime-full-census.md).
27. XAI-IDS, [E5 TreeSHAP multi-seed results](e5-stage1-multiseed.md).
28. XAI-IDS, [E5 TabNet KernelSHAP census](e5-kernelshap-census.md).
29. XAI-IDS, [E5 alert coverage and runtime](e5-stage1-lime-full-census.md).
30. XAI-IDS, [E6 explanation quality](e6-explanation-quality.md).
31. XAI-IDS, [E6 real-neighbor evaluation](e6-real-neighbors.md).
32. XAI-IDS, [SIMARGL grouped-vector E6 Stage 1](e6-simargl-grouped-vector-stage1.md).
33. XAI-IDS, [E6 feature-deletion ablation](e6-deletion-ablation.md).
34. XAI-IDS, [IoT-23 Capture 3 packetization sensitivity](e6-iot23-capture3-packetization.md).
35. XAI-IDS, [RQ5 feature-reference comparison](rq5-feature-reference.md).
36. XAI-IDS, [CTU-IDSEVAL-6 cross-dataset Stage 1 transfer diagnostic](ctu-idseval6-stage1-transfer.md) and [hash-bound receipts](results/ctu-idseval6-stage1-transfer-20261219.json).
37. XAI-IDS, [MedBIoT Mirai lock transfer protocol/results](e6-medbiot-mirai-lock-transfer.md) and [preflight, score, and PSI receipts](results/e6-medbiot-mirai-lock-preflight-20261220.json).
38. S. Ö. Arık and T. Pfister, “TabNet: Attentive Interpretable Tabular Learning,” *Proceedings of the AAAI Conference on Artificial Intelligence*, vol. 35, no. 8, pp. 6679–6687, 2021. [AAAI paper](https://ojs.aaai.org/index.php/AAAI/article/view/16826).
39. N. V. Chawla, K. W. Bowyer, L. O. Hall, and W. P. Kegelmeyer, “SMOTE: Synthetic Minority Over-sampling Technique,” *Journal of Artificial Intelligence Research*, vol. 16, pp. 321–357, 2002. [DOI: 10.1613/jair.953](https://doi.org/10.1613/jair.953).
40. G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye, and T.-Y. Liu, “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” *Advances in Neural Information Processing Systems*, vol. 30, 2017. [NeurIPS paper](https://papers.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html).
41. M.-E. Mihailescu, D. Mihai, M. Carabas, M. Komisarek, M. Pawlicki, W. Hołubowicz, and R. Kozik, “The Proposition and Evaluation of the RoEduNet-SIMARGL2021 Network Intrusion Detection Dataset,” *Sensors*, vol. 21, no. 13, 4319, 2021. [DOI: 10.3390/s21134319](https://doi.org/10.3390/s21134319).
42. M. Tavallaee, E. Bagheri, W. Lu, and A. A. Ghorbani, “A Detailed Analysis of the KDD CUP 99 Data Set,” in *2009 IEEE Symposium on Computational Intelligence for Security and Defense Applications*, pp. 1–6, 2009. [DOI: 10.1109/CISDA.2009.5356528](https://doi.org/10.1109/CISDA.2009.5356528).
43. I. Sharafaldin, A. H. Lashkari, and A. A. Ghorbani, “Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization,” in *Proceedings of the 4th International Conference on Information Systems Security and Privacy (ICISSP)*, pp. 108–116, 2018. [DOI: 10.5220/0006639801080116](https://doi.org/10.5220/0006639801080116).
44. H. Lawrence, U. Ezeobi, O. Tauil, J. Nosal, O. Redwood, Y. Zhuang, and G. Bloom, “CUPID: A labeled dataset with Pentesting for evaluation of network intrusion detection,” *Journal of Systems Architecture*, vol. 129, 102621, 2022. [DOI: 10.1016/j.sysarc.2022.102621](https://doi.org/10.1016/j.sysarc.2022.102621).
45. Colorado University Pentesting Intrusion Dataset, [official project page and package listing](https://www.cupid.directory/) and [publisher data-processing notebook](https://cupid.directory/CUPID-Data-Processing.html), accessed 20 December 2026.
46. XAI-IDS, [hyperparameter search protocol](tabnet-tuning-protocol.md).
47. XAI-IDS, [E2/E3 with validation-selected settings](e2-e3-tuned-tabnet.md).
48. XAI-IDS, [CICIDS-2017 duplicate-row diagnostic](results/cicids-raw-duplicates-stage2-20261222.json).
49. XAI-IDS, [full E1–E6 replay of 22 December 2026](results/colab-full-replay-20261222.md).
