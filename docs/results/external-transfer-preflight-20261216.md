# Tiền kiểm nguồn chuyển miền ngoài

**Ngày kiểm tra:** 16/12/2026  
**Kết luận:** Không đưa TRUST Lab vào phép chấm E1 hay mẫu số nghiệm thu.

## Nguồn và phạm vi dự kiến

TRUST Lab là ứng viên cho một phép thử bổ sung CICIDS-2017 → capture testbed độc lập. Bài báo mô tả dữ liệu gồm 16 file theo lớp, khoảng 4,6 triệu bidirectional flow, trích bằng CICFlowMeter; mỗi capture session chứa benign hoặc một họ attack. Đây là capture từ testbed ảo hóa có kiểm soát, không phải lưu lượng production. Bài báo khuyến nghị chia theo file/session để tránh leakage ([bài báo, mục 3.1](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1803271/full)); dữ liệu được công bố tại [DOI 10.82432/10317/21203](https://doi.org/10.82432/10317/21203).

Đã khóa tham chiếu kho tác giả GitHub tại commit `c207488ba85804d74ff82413122e9762b7a4c529` (commit date `2026-09-04T09:00:50Z`). Preflight tải file canonical `Datasets/PortScan/PortScan.csv.gz`, không dùng bản `PortScan_recovered.csv.zip`. Git blob SHA-1 `fc126471eeb441674e47b56cafa5708e038b1a93` khớp chính xác nội dung tải về; SHA-256 nội dung là `8690f084767333bb01ce1e7ecd420c95631aaaa7c92caab59f27deca4c0a3c16`.

Header có 79 cột, gồm `Label` và các cột đo flow. Bảy đặc trưng trong protocol CICIDS improved có tên tương ứng trong schema TRUST Lab dưới các alias CICFlowMeter rút gọn (`Pkt Len Std`, `TotLen Bwd Pkts`, `Bwd Pkt Len Mean`, `Bwd Pkt Len Max`, `TotLen Fwd Pkts`, `Pkt Len Mean`, `Pkt Len Max`). Kiểm tên cột chỉ xác nhận khả năng ánh xạ ban đầu, không xác nhận tương đương build extractor hoặc phân phối.

## Lý do loại

Archive `PortScan.csv.gz` không qua kiểm tra toàn vẹn gzip: `gzip -t` trả `unexpected end of file`; luồng giải nén dừng ở 33.361.601 byte, không có footer gzip (`eof=false`), trong khi ISIZE ở header khai báo `4.266.960.192` byte (modulo 2³²). Vì byte tải về khớp Git blob SHA của commit đã khóa, đây là lỗi trong artifact được công bố tại đường dẫn đó chứ không phải sai khác do tải nhầm commit.

Không dùng dữ liệu lỗi để ước lượng số dòng, gán nhãn, train, chọn threshold hoặc chấm metric. Không có kết quả external-transfer từ TRUST Lab được tạo. Do cổng dữ liệu toàn vẹn thất bại, không tiếp tục suy diễn từ việc tên cột tương thích. Vì vậy mẫu số chính SIMARGL2021 public v1 `LABEL`, báo cáo riêng SIMARGL2022 v1 `ALERT`, cùng các kết quả E1 hiện có giữ nguyên; TRUST Lab không thay thế dữ liệu hoặc kết quả nào.

Để mở lại phép thử này cần lấy archive hoàn chỉnh từ endpoint dữ liệu chính thức/được tác giả xác nhận, xác minh toàn vẹn và schema, rồi khóa rõ train/validation chỉ trên CICIDS-2017 và test theo toàn bộ capture/session TRUST trước khi xem score. Nếu nguồn không cung cấp artifact toàn vẹn, phép bổ sung bị loại khỏi deliverable.
