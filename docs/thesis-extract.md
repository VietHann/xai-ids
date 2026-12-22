# HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG

## TRÍCH YẾU ĐỀ ÁN TỐT NGHIỆP THẠC SĨ KỸ THUẬT

### NGHIÊN CỨU VÀ ỨNG DỤNG XAI ĐỂ GIẢI THÍCH CẢNH BÁO TRONG PHÁT HIỆN XÂM NHẬP MẠNG

- Tác giả: Thạch Tuấn Cường
- Chuyên ngành: Hệ thống thông tin · Mã số: 8.48.01.04
- Lớp: M25CQHT01-B · Định hướng: Ứng dụng
- Người hướng dẫn khoa học: TS. Quản Trọng Thế; TS. Trịnh Ngọc Trúc
- Hà Nội — 2027

---

## Tóm tắt

Đề án xây dựng và đánh giá một pipeline phát hiện xâm nhập mạng có khả năng giải thích, với mục tiêu xem xét đồng thời hiệu năng phân loại, chất lượng giải thích và khả năng tái lập. Hệ thống dùng LightGBM làm cổng nhị phân Normal/Attack ở Stage 1; các mẫu được cổng chuyển tiếp đi vào TabNet để nhận dạng loại tấn công ở Stage 2. Threshold được chọn trên validation theo ngân sách FPR đã định. Với mỗi kết quả, nghiên cứu ghi nhận split, schema, seed, ngưỡng và provenance để phân biệt bằng chứng phần mềm với bằng chứng thực nghiệm. XAI gồm TreeSHAP, LIME và masks của TabNet. Các khái niệm additivity, fidelity với đầu ra mô hình, agreement, stability và runtime được báo cáo riêng; một thuộc tính không được dùng thay cho thuộc tính khác.

Câu hỏi nghiên cứu tập trung vào lợi ích của kiến trúc hai giai đoạn so với baseline một tầng, tác động của resampling cho Stage 2, chi phí giải thích cảnh báo và độ tin cậy của các giải thích. Ma trận chính có 105 lượt E1 (7 mô hình × 3 nguồn × 5 seed), cùng 40 lượt E2 và 40 lượt E3 trong phạm vi NSL-KDD và CICIDS-2017. Nguồn SIMARGL trong mẫu số chính là archive RoEduNet-SIMARGL2021 public v1 với trường `LABEL`; SIMARGL2022 v1 có trường `ALERT` được phân tích riêng và không gộp vào mẫu số. Theo thiết kế, SIMARGL được dùng cho Stage 1 và giải thích cảnh báo; Stage 2 được đánh giá trên NSL-KDD và CICIDS-2017.

## Phương pháp và bảo đảm thực nghiệm

Dữ liệu được xử lý theo schema và pipeline đã fit trên partition huấn luyện; các lựa chọn threshold dựa trên validation rồi được giữ cố định khi đo test. Chỉ số được báo theo lớp và kèm support để thể hiện ảnh hưởng của lớp hiếm. Kết quả oracle của Stage 2 được tách khỏi kết quả end-to-end vì mẫu bị Stage 1 bỏ sót không thể được Stage 2 phục hồi. Các kiểm tra identity/hash và receipts cho phép nối kết cấu hình, artifact và đầu ra. Full suite kiểm tra hồi quy phần mềm, song pass của test không được diễn giải thành metric mô hình.

Dữ liệu ngoài miền được phân loại rõ là transfer diagnostic nếu khác extractor, có coverage join thấp, nhãn publisher chưa adjudicate độc lập hoặc chỉ có ít capture. Ví dụ, phép chuyển CICIDS E1 frozen sang CTU-IDSEVAL-6 v1 chỉ ghép được 8,33% flow rows; do đó số đo trên phần ghép được không ước lượng generalization cho toàn capture. Các capture đơn lớp không thể cung cấp đầy đủ FPR và FNR. Kết quả SIMARGL2021 giữ đúng nhãn `LABEL`; bộ SIMARGL2022 `ALERT` không được dùng để thay thế dữ liệu 2021 đã khóa. Các giới hạn này được giữ nguyên trong báo cáo để tránh trộn phiên bản hay nâng mức kết luận vượt quá thiết kế.

## Kết quả chính

Trong các split đã chạy, kết quả không cho thấy kiến trúc hai tầng hoặc k-Means SMOTE vượt trội ổn định so với baseline một tầng. LightGBM một tầng có macro-F1 E3 cao hơn các đối chứng hai tầng ở các split được đánh giá. Threshold đạt ngân sách FPR trên validation không bảo đảm cùng FPR trên test hoặc nguồn mới. Vì vậy, kết quả ủng hộ việc báo cáo đầy đủ trade-off giữa bỏ sót, cảnh báo nhầm và phân loại đa lớp thay vì tuyên bố một cấu hình tối ưu phổ quát.

Cấu hình chính của Stage 2 là TabNet và k-Means SMOTE với tham số cố định. Tìm tham số trên validation (seed 42) được chạy như phép bổ sung về độ nhạy: các lượt E2/E3 dùng tham số này được báo cáo riêng và không thay số liệu chính.

E5 tạo giải thích cho alert qua gate trên các census đã đo. E6 bổ sung đánh giá deletion, real-neighbor và dependency-block. Với phép thay nhóm đặc trưng bằng median/mode, chênh lệch score-change giữa top-5 và nhóm ngẫu nhiên dương trong các tổ hợp dataset-stage đã báo cáo. Đây là bằng chứng về độ nhạy điểm số dưới một phép can thiệp cụ thể; thao tác có thể tạo flow lai không hợp lệ, nên chưa chứng minh tính faithful trong vận hành hay quan hệ nhân quả. LIME có fidelity trái chiều và thấp ở một số cấu hình, do đó không thể suy từ việc sinh được lời giải thích sang việc lời giải thích đó đáng tin. SHAP additivity chỉ xác nhận tính nhất quán của phép cộng đóng góp theo định nghĩa đã dùng, không xác nhận tính hữu ích cho chuyên viên SOC.

Các phép transfer ngoài miền cung cấp bằng chứng bổ sung về suy giảm và bất định. Trên CTU-IDSEVAL-6 v1, năm model LightGBM CICIDS đóng băng cho FNR trung bình 85,27% (SD 7,83 điểm phần trăm) trên phần dữ liệu ghép được; coverage 8,33% và khác biệt extractor giới hạn khả năng suy rộng. Trên CUPID Human-Labeled.csv, phép diagnostic dùng nguyên model và threshold CICIDS ghi nhận FNR 89,85% ± 7,00 điểm phần trăm, FPR 7,79% ± 0,45 điểm phần trăm và ROC-AUC 0,6716 ± 0,0496. File không có khóa capture/session và nhãn chưa adjudicate độc lập; đây không phải holdout xác nhận. Những phép đo này cho thấy cần kiểm soát domain shift và chất lượng ghép/nhãn trước khi khẳng định khả năng tổng quát.

## Sản phẩm và kết luận

Repo cung cấp pipeline offline để train, đóng gói, nạp model, detect, giải thích và xuất báo cáo cho flow features. Clean-room rerun NSL-KDD seed 42 cho mixed input 4 dòng với 2 alert và 2 explanation; clear input 2 dòng không phát alert và không gọi Stage 2. Trên test NSL-KDD 22.544 dòng, FPR/FNR là 8,444%/17,619% và macro-F1 hai tầng là 0,62549. Smoke test từ source ZIP cũng chạy mixed/clear cho CICIDS-2017 và SIMARGL2021 public-LABEL; ba nguồn đều xuất JSON/HTML và giải thích hai cảnh báo ở mẫu mixed. Đây là kiểm tra offline CLI, không phải metric đại diện hoặc holdout mới ([receipt E2E](results/core-three-benchmark-source-zip-e2e-20261221.json)). Full packet suite trên đúng source ZIP commit `b2ef2bd` đạt **472 passed, 1 skipped, 19 warnings trong 55,46 giây**; package suite đạt **4/4 trong 4,58 giây**. Skip duy nhất cần prepared SIMARGL strict-forward artifact local-only. Checkout code `be8f26b` có artifact đó và đạt **473 passed, 0 skipped, 19 warnings trong 76,87 giây**. Audit leakage code có focused regression **50 passed, 4 warnings trong 10,42 giây** ([receipt source suite](results/test-suite-final-source-archive-20261221.md), [receipt checkout](results/test-suite-local-checkout-final-20261221.md), [receipt leakage audit](results/data-leakage-code-audit-20261221.md)). Warnings là dependency/TabNet notices, không phải test failures. Đây là bằng chứng hồi quy phần mềm, không phải chất lượng mô hình. Mốc 22/12/2026: **553 passed, 0 skipped** ([receipt](results/test-suite-20261222-current-head.md)); bảng E2–E4 hiện hành lấy từ [lượt replay 22/12](results/colab-full-replay-20261222.md).

Đề án đóng góp một pipeline hai giai đoạn có XAI, protocol đánh giá nhiều chiều và bộ artifacts/receipts cho phép kiểm tra lại. Kết quả không xác nhận hai tầng tốt hơn baseline một tầng, không chứng minh ổn định trên capture độc lập và chưa xác nhận hiệu quả vận hành SOC. Chưa có nhãn packet-level được adjudicate độc lập, reviewer SOC với phiếu chấm, đầu vào PCAP/live và SLA. Do đó sản phẩm hiện nên được hiểu là nguyên mẫu nghiên cứu chạy offline trên flow features. Bước hoàn thiện học thuật cần rà soát tài liệu tham khảo, kiểm tra thể thức PTIT, xác nhận các số liệu cuối với receipts và được người hướng dẫn duyệt trước khi nộp.

**Từ khóa:** phát hiện xâm nhập mạng; XAI; LightGBM; TabNet; SHAP; LIME; chuyển miền.
