# Audit thứ tự bảng và biểu đồ E6

## Phát hiện

Khi dựng lại report từ receipts đã khóa bằng `Framework/report_research.py`,
hai bảng `e6-real-neighbor-overall.csv` và `e6-real-neighbor-by-class.csv`
có cùng giá trị nhưng thứ tự hàng khác aggregate đã công bố. Biểu đồ E6 Stage 2
lấy thứ tự phương pháp theo lần xuất hiện đầu tiên trong bảng nên hai lượt có
thể đảo `grouped` và `standard` trên NSL-KDD.

## Sửa và xác minh

- Xuất hai bảng theo thứ tự ổn định: bộ dữ liệu, phương pháp, metric/lớp.
- Cố định thứ tự biểu đồ: NSL-KDD grouped, NSL-KDD standard, CICIDS-2017 standard.
- Thêm regression test cho thứ tự hàng và nhóm biểu đồ.
- So với aggregate trước đó: mọi hàng và giá trị E6 giữ nguyên; hai PNG E6
  Stage 2 giống từng pixel. SVG LIME giữ nguyên hình học/nội dung sau khi bỏ
  metadata thời gian và ID nội bộ do Matplotlib sinh ngẫu nhiên.
- Report mới vẫn xuất đủ 21 CSV, 11 PNG và 1 SVG.

Lượt kiểm cuối sau khi áp dụng sửa đổi: **11 test report passed**; full suite
**378 passed, 0 skipped, 4 warnings trong 43,99 giây**. Đây là sửa độ ổn định
của artifact trình bày; không thay đổi metric nghiên cứu hoặc dữ liệu đầu vào.
