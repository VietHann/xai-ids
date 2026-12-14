# E6: protocol review explanation bởi analyst

**Trạng thái: protocol và phiếu trống đã chuẩn bị; chưa có reviewer thực hiện.** Không ghi đây là bằng chứng E6 hoàn tất. Review con người bổ sung cho phép đo fidelity, agreement, stability và runtime; không thay những phép đo đó.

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

Phiếu trống: [e6-soc-review-template.csv](results/e6-soc-review-template.csv). Hiện chưa có case IDs hay rating. Chỉ điền sau khi khóa tập và gói case ở thư mục local; không commit dữ liệu theo dòng, ID có thể truy ngược hoặc đánh giá reviewer chưa đồng ý công bố.

## Điều kiện để đóng

Protocol này chỉ chuẩn bị cách làm. E6 human review chỉ được đánh dấu xong khi có reviewer đủ chuyên môn, rating độc lập, support đầy đủ, agreement/inter-rater report và ca bất lợi. Nếu không có reviewer hoặc capture mới, giữ trạng thái thiếu bằng chứng; không suy diễn từ phiếu hoặc demo.
