# CICIDS 2017 → 2018: kiểm tương thích trước khi chấm

**Quyết định: chưa đưa CSV 2018 vào checkpoint 15 đặc trưng của 2017.**
[Đối chiếu tên](data-provenance-and-holdout.md) còn đúng 15/15, nhưng
chưa xác minh được build/export settings chính xác ở cả hai nguồn. Các
thống kê dưới đây giúp loại giả định sai về schema; không đo hiệu năng
mô hình hay chứng minh hai tập tương đương.

## Mức bằng chứng theo đặc trưng

| Cột 2017 | Đã kiểm được | Chưa chứng minh |
|---|---|---|
| Destination Port | Alias duy nhất, giá trị trong mẫu đều là số nguyên 0–65.535 | Hướng có được giữ nhất quán qua quy tắc ngắt flow/timeout giữa hai release |
| Total Length of Fwd Packets | Tài liệu mô tả tổng kích thước theo chiều đi, đơn vị byte | Cùng định nghĩa payload, chiều đi và ranh giới flow giữa hai build |
| Total Length of Bwd Packets | Tương tự theo chiều về; đối chiếu với mean × số gói | Một dòng mẫu 2017 không khớp; chưa xác định lý do hay tính đồng nhất ở các ngày khác |
| Subflow Fwd Bytes; Subflow Bwd Bytes | Tài liệu mô tả kích thước trung bình theo subflow, không phải tổng mặc định | Khi nào bộ đếm subflow tăng, phép làm tròn/chia và bản extractor; gần bằng tổng trong mẫu không chứng minh là cột thay thế |
| Bwd Packet Length Mean; Avg Bwd Segment Size | Hai cột bằng nhau trên cả mẫu 2017/2018; công thức mã nguồn công khai dùng tập kích thước hướng về | Cùng định nghĩa gói/payload và tập gói được đếm ở cả hai release |
| Bwd Packet Length Max | Đại lượng max về mặt ngữ nghĩa và alias không mơ hồ | Cùng tập gói chiều về, sentinel khi không có gói chiều về |
| Packet Length Std; Packet Length Variance | Kiểm `std² ≈ variance` trong các mẫu; std có đơn vị byte, variance byte² nếu dùng cùng thống kê byte | 5 dòng 2017 không khớp ở dung sai đã chọn. Chưa xác minh cùng bộ gói, xử lý flow rỗng hoặc phiên bản export |
| Packet Length Mean; Max Packet Length | Mean không lớn hơn max trong mẫu; mã nguồn dùng thống kê kích thước của flow | Cùng bộ gói/mẫu số; không giả định mọi release đếm gói đầu giống nhau |
| Average Packet Size | Là cột riêng; mẫu có quan hệ khác mẫu số so với Packet Length Mean | Cần xác minh chính xác mẫu số và hành vi theo build; không có phép đổi tên thay hai cột cho nhau |
| Init_Win_bytes_forward; Init_Win_bytes_backward | Alias theo chiều và có sentinel `-1` cho cả hai release trong mẫu | Sentinel theo giao thức, thời điểm lấy giá trị cửa sổ, cập nhật chiều về và cách xử lý hướng; không đổi `-1` thành 0 tùy tiện |

[CICFlowMeter công khai](https://github.com/ahlashkari/CICFlowMeter/blob/master/src/main/java/cic/cs/unb/ca/jnetpcap/BasicFlow.java)
cho thấy thống kê kích thước và phép chia cho số gói là hai đường tính;
giá trị cửa sổ TCP theo hướng cũng có logic riêng. **Nhánh hiện tại của
mã nguồn không phải bằng chứng rằng cả hai CSV lịch sử được export từ
đúng build đó.** [Tài liệu UNB](https://www.unb.ca/cic/datasets/ids-2018.html)
mô tả schema và pipeline 2018; [nghiên cứu tái kiểm](https://intrusion-detection.distrinet-research.be/CNS2022/index.html)
ghi nhận vấn đề feature/nhãn, nên cần giữ version rõ.

## Đối chiếu số hữu hạn, không đụng model

Đọc **128 KiB đầu** của mỗi trong hai CSV 2017 cục bộ và hai CSV 2018 từ
AWS, bỏ dòng cuối nếu cắt giữa chừng. Chỉ dùng dòng hoàn chỉnh: 708 dòng
2017 và 670 dòng 2018, **không phải mẫu ngẫu nhiên**. So số học với
`rel_tol=1e-6, abs_tol=1e-6`. Không công bố dữ liệu từng dòng, không
chọn ngưỡng và không chạy checkpoint trên chúng.

| Đối chiếu | 2017 | 2018 |
|---|---:|---:|
| Bwd mean ≈ Bwd segment average | 708/708 | 670/670 |
| Subflow Bwd Bytes ≈ tổng độ dài Bwd | 707/708 | 670/670 |
| Subflow Fwd Bytes ≈ tổng độ dài Fwd | 708/708 | 670/670 |
| Average Packet Size ≈ Packet Length Mean | 28/708 | 198/670 |
| Average Packet Size × số gói ≈ Packet Length Mean × (số gói + 1) | 708/708 | 670/670 |
| Std² ≈ Variance | 703/708 | 670/670 |
| Init window có giá trị -1, Fwd / Bwd | 118 / 203 | 39 / 255 |

Quan hệ có `+1` là quan sát nhất quán trong các prefix, không chứng minh
cơ chế đếm hay nguyên nhân ở mọi flow. Tần suất sentinel không so như ước
lượng dân số, vì prefix không có sampling frame chung. Xem
[thống kê gộp](results/cicids-cross-version-preflight.json).

## Quy tắc cho bước xác nhận tiếp

- Cần manifest nguồn/extractor, công thức theo từng cột, giá trị thiếu,
  hướng, nhóm ngày/capture và mapping nhãn xác thực. Xác nhận kiểu dữ liệu,
  trùng lặp và đôi nhãn mâu thuẫn trước khi chấm.
- Nếu không xác minh được 15/15, không ép dữ liệu 2018 vào recipe 2017.
  Có thể thiết kế phép đo mới trên tập cột đã xác minh, train/tune và chọn
  ngưỡng **chỉ trên 2017**, đóng băng trước mọi lần chấm 2018 và ghi đây là
  mô hình khác. Chưa khởi chạy phép đo đó.
- Không coi 2018 là nguồn sensor SIMARGL hay là thay thế cho các bộ nghiệm
  thu. Vẫn giữ SIMARGL public là thực nghiệm riêng.
