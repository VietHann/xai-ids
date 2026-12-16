# E6: protocol review explanation bởi analyst

**Trạng thái: nghiên cứu bổ sung tùy chọn; protocol và phiếu trống đã chuẩn bị, chưa có reviewer thực hiện.** Đề cương bàn giao gốc yêu cầu đo fidelity, agreement, stability và runtime; các phép đo định lượng đó đã có báo cáo riêng. Chấm phiếu SOC không phải điều kiện để hoàn tất phần bàn giao hiện tại, và không được xem như đã có kết quả khi chưa có rating.

## Mục tiêu

Đánh giá analyst có đọc được giải thích, xác định điểm cần điều tra và phân biệt cảnh báo hữu ích với false alarm hay không. Bài review không hỏi analyst suy ra “nguyên nhân thật” từ attribution; các bộ dữ liệu nghiên cứu là flow benchmark có nhãn, không phải capture SOC trực tiếp.

## Thiết kế đề xuất

1. Dùng hai reviewer độc lập có kinh nghiệm IDS/SOC. Chạy pilot 10–15 case trước để thống nhất cách dùng phiếu và ước lượng thời gian; không đưa pilot vào mẫu chính nếu đổi rubric hoặc giao diện.
2. Lấy case từ test split đã cố định, không đổi model, threshold, explanation hay tập lấy mẫu sau khi xem phản hồi. Phân tầng theo dataset, nhãn thật, nhãn dự đoán và quyết định gate; oversample false alarm/lớp hiếm để có đủ tình huống review, nhưng báo riêng số lượng và không diễn giải tỉ lệ mẫu thành prevalence.
3. Mỗi case có flow feature summary, Stage 1 decision/score, Stage 2 predicted attack type khi có, explanation text/feature ranking, và opaque case key. Ẩn nhãn thật, tên phương pháp và model seed trong vòng rating. Xáo trộn thứ tự case và phương pháp; mỗi reviewer xem cùng case/method set.
4. SIMARGL chỉ có Stage 1 và lý do alert theo thiết kế gốc. Không tạo Stage 2 rating cho SIMARGL. Không dùng SIMARGL2022 sensor thay cho SIMARGL2021 public-LABEL trong kết quả chính.
5. Sau rating độc lập, tổng hợp điểm và bất đồng; nếu muốn adjudication, giữ nguyên rating ban đầu và ghi phần đã adjudicate riêng. Không dùng feedback để sửa model rồi tính điểm lại trên cùng test cases như đánh giá độc lập.

## Rubric mỗi explanation

Chấm 1–5 (1 = không đạt, 5 = tốt) và ghi ví dụ ngắn khi chọn 1 hoặc 5:

- **Dễ hiểu:** có thể nêu lại lý do cảnh báo/phân loại mà không cần suy đoán thêm.
- **Liên quan:** các đặc trưng được nêu giúp giải thích chính quyết định đang xem.
- **Cụ thể:** giải thích phân biệt được case này với loại lưu lượng khác, thay vì liệt kê đặc trưng chung chung.
- **Hữu ích cho triage:** reviewer biết bước điều tra tiếp theo hoặc lý do cần xem lại.
- **Mâu thuẫn / thiếu thông tin:** đánh dấu có/không; nếu có, ghi trường hợp cụ thể.

Ghi riêng đánh giá *detection rationale* và *attack-type rationale*. Không quy điểm cao thành faithfulness/causality. Thu nhận thời gian review theo case như mô tả tác vụ, không xem là SLA SOC.

## Báo cáo

- Công bố số reviewer, kinh nghiệm mô tả, case count theo dataset/true class/predicted class/gate outcome, số missing/abstain và thời lượng.
- Báo median/IQR và phân bố rating cho từng dimension, method, tầng và strata. Báo raw agreement và weighted Cohen's κ cho hai reviewer; nếu số reviewer thay đổi, chọn thống kê agreement phù hợp và nêu rõ trước khi chấm chính.
- Đưa các bất đồng và ca khó vào phụ lục đã khử định danh. Không chỉ báo trung bình gộp; ghi support và false alarm/rare class rõ ràng.
- Tách kết quả theo nguồn public-LABEL, SIMARGL strict split, CICIDS row split và CICIDS day-heldout. Chúng trả lời các câu hỏi khác nhau.

## Artifact

Phiếu schema trống: [e6-soc-review-template.csv](results/e6-soc-review-template.csv). Đã chuẩn bị **pilot packet mù local** tại `.local/runs/e6-soc-review-packet/blinded/`: [ZIP để chuyển cho reviewer](../.local/runs/e6-soc-review-packet/E6-SOC-pilot-blinded.zip), [HTML 33 explanation cards](../.local/runs/e6-soc-review-packet/blinded/review-packet.html), [form Reviewer 1](../.local/runs/e6-soc-review-packet/blinded/rating-form-R1.csv), [form Reviewer 2](../.local/runs/e6-soc-review-packet/blinded/rating-form-R2.csv), rubric/hướng dẫn và SHA-256 manifest. ZIP đã kiểm integrity, gồm 6 tệp mù, không chứa answer key; SHA-256 ZIP `65aa0b8216990962db73516c2d57c0c50eeaa5180a3661aafc95e41bd7459ec9`. Hai form có 33 dòng chưa rating và cùng thứ tự case/method. `.local/` bị Git ignore; không đưa dòng dữ liệu hay mapping vào commit.

Packet gồm 13 case từ các test split đã dùng: 5 NSL-KDD, 5 CICIDS-2017 và 3 SIMARGL2021 public-LABEL. Hai nguồn đầu mỗi case có Stage 1 và hai giải thích Stage 2; SIMARGL chỉ có Stage 1. Case có một Normal/BENIGN false alert và một số lớp attack theo nguồn; đây là mẫu pilot nhỏ, không ước lượng prevalence hay đại diện capture/SOC thật. Hai phiếu có cùng case/explanation order, còn tên phương pháp và nhãn thật chỉ trong `.local/runs/e6-soc-review-packet/private-answer-key.json`; giữ mapping này kín tới khi cả hai lượt rating độc lập kết thúc. Kiểm tra lại ngày 16/12/2026 xác nhận cả hai form vẫn chưa có rating.

Các explanation được tạo bằng `Framework/e5_explain_alerts.py` trên bundle seed 42 đã xác minh. Với SIMARGL, runner kiểm hash dữ liệu test/train, checkpoint, score và ngưỡng theo receipt E6; TreeSHAP additivity sai tối đa `2.66e-14`. Bản sao bundle hardlink được cô lập trong `.local` để các kiểm tra an toàn của runner vẫn chạy; nguồn gốc không bị sửa. Packet không chứng minh capture độc lập, độ tin cậy chuyên gia hay chất lượng SOC cuối cùng.

## Điều kiện để đóng

Protocol này chỉ chuẩn bị cách làm cho một nghiên cứu tiếp nối tùy chọn. Nếu nhóm muốn công bố đánh giá analyst/SOC, chỉ đánh dấu hoàn tất khi có reviewer đủ chuyên môn, rating độc lập, support đầy đủ, agreement/inter-rater report và ca bất lợi. Hiện không có rating nên báo cáo không đưa ra kết luận về tính hữu ích với analyst; điều này không làm thay đổi các kết quả E6 định lượng đã báo cáo.
