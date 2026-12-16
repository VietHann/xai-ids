# Kiểm chuyển nguồn CICIDS: protocol trước thực nghiệm

**Protocol chuyển 15 đặc trưng chưa chấm test và không đổi mô hình demo.**
Không nạp checkpoint CICIDS2017 gốc 15 cột vào CSV 2018 gốc:
[preflight](cicids-cross-version-preflight.md) chưa chứng minh tương thích
ngữ nghĩa cho 15 cột. Một phép khác đã hoàn tất trên hai archive *improved*
của tác giả, với mô hình Stage 1 7 đặc trưng riêng; xem
[kết quả 10 ngày](cicids-improved-transfer-full.md). Không gộp phép đó với
protocol 15 đặc trưng này hoặc dùng kết quả 2017 đã xem làm test mới.

## Nguồn và phạm vi

Dùng cặp **CICIDS2017_improved** (nguồn huấn luyện) và
**CSECICIDS2018_improved** (test độc lập theo đợt thu) của Liu và cộng sự,
[CNS 2022](https://intrusion-detection.distrinet-research.be/CNS2022/index.html).
Cặp archive lấy từ [chỉ mục tác giả](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/),
không trộn bản gốc, bản AWS hay mirror. [Tài liệu extractor](https://intrusion-detection.distrinet-research.be/CNS2022/Tools_Documentation.html)
ghi các thay đổi tạo flow. Dùng chung nguồn công bố để giảm khác biệt
cách trích xuất; không suy ra hai tập hoàn toàn tương đương. Đây là phép
kiểm bổ sung Stage 1, không thay P4 chính, SIMARGL hoặc số CIC gốc.

## Điều kiện trước khi chấm

1. Xác minh archive, ghi URL, SHA-256, kích thước, các thành viên và nhóm
   ngày/capture thực tế; kiểm schema từng CSV và số dòng qua từng bộ lọc.
   Không chia ngẫu nhiên theo dòng. Train trên các ngày 2017 trước ngày
   cuối, validation trên ngày 2017 cuối; dùng toàn bộ ngày 2018 hợp lệ
   làm test. Không dùng score 2018 để loại ngày hay sửa recipe.
2. Xem xét 15 cột hiện dùng theo thứ tự của preflight. Giữ đúng các cột
   có ngữ nghĩa, đơn vị, hướng, kiểu và sentinel xác minh được ở cả hai
   release. Ghi bằng chứng theo cột, phần loại và danh sách cột đóng băng
   trước huấn luyện. Nếu không xác minh được đủ 15 cột, đặt tên cấu hình
   tập con riêng; dừng nếu không xác lập được tập con đáng tin. Không bù
   giá trị giả để ép schema. Không đưa IP, timestamp, ID, nhãn hoặc metadata
   gán nhãn vào đặc trưng.
3. Theo [hướng dẫn nhãn của tác giả](https://intrusion-detection.distrinet-research.be/CNS2022/Dataset_Download.html),
   dùng Attempted = Normal cho kết quả chính, báo độ nhạy khi loại
   Attempted khi chấm. Không xem Attempted là một lớp dự đoán. Khóa danh
   sách nhãn đã xác minh, báo số dòng không ánh xạ và các nhóm thiếu lớp.
   Không mặc định mọi nhãn lạ là Attack. Một ngày không có Attack thì
   FNR ghi N/A, không ghi 0%.
4. Train LightGBM Stage 1 mới với seed 42, không resample, giữ cài đặt mô
   hình hiện hành và fit biến đổi chỉ trên train 2017. Chọn ngưỡng thấp
   nhất hợp lệ trong các ngưỡng ứng viên đạt FPR validation ≤ 1%, với quy
   tắc hòa điểm cố định; nếu không có ứng viên hợp lệ, dùng ngưỡng không
   phát cảnh báo và đánh dấu rõ. Khóa mã, thư viện, input manifest, cột,
   mapping, model và cutoff trước khi xem score test 2018.

## Kết quả cần lưu

- Mỗi ngày/capture: TP, TN, FP, FN, support, FPR và FNR, thời gian xử lý,
  số dòng loại và lý do. Báo micro và theo ngày; không giả định các dòng
  trong cùng capture độc lập.
- Ghi thêm độ nhạy trên vector test chưa thấy trong train/validation,
  không sửa ngưỡng và không công bố hash từng dòng. Báo riêng vector trùng
  nhãn mâu thuẫn. Phải giữ số liệu test toàn bộ sau kiểm đầu vào làm kết
  quả chính; không thay bằng tập con tốt hơn.
- FPR ≤ 1% trên validation không phải cam kết trên test. Nếu FPR test
  vượt 1% hoặc tỷ lệ bỏ sót cao, báo thẳng theo ngày. Chưa có SLA FNR đã
  thống nhất, không dùng ngưỡng đạt/tượt tự đặt để tuyên bố nghiệm thu.
- Chỉ công bố số tổng hợp và manifest tái lập phù hợp quyền chia sẻ.
  Không đưa dữ liệu gốc, model hay alert từng dòng lên GitHub. Kết quả
  là kiểm chuyển đợt thu học thuật, không chứng nhận IDS thực tế.

## Kiểm đầu vào đã thực hiện

- 2017 improved: đã tải đủ archive **343.549.013 byte** từ tác giả;
  SHA-256 `97fdb91d339e2d8cf5627f981b831e5e7e400b981c58181c451a38fd03c48883`.
  Có đúng 5 CSV theo ngày. Chưa kiểm CRC toàn archive hoặc đọc toàn bộ dòng.
- 2018 improved: HTTP Range trả 206. Đọc 128 KiB cuối để lấy danh mục ZIP,
  rồi tối đa 64 KiB nén từ đầu mỗi member để đọc header. Có **10 CSV**;
  archive 10.426.851.729 byte, tổng CSV giải nén 36.044.466.483 byte.
  **Chưa tải full 2018** hoặc xác minh SHA-256 toàn archive.
- Sau khi bỏ khoảng trắng ở tên cột, cả **15/15 file** có cùng thứ tự
  **91 cột**, gồm `Label` và `Attempted Category`. Đây là kết quả kiểm
  schema, chưa chứng minh công thức đặc trưng, chất lượng nhãn hoặc điểm
  mô hình. Kiểm tiếp bằng streaming; không giải nén toàn bộ 2018 xuống đĩa.

### Kiểm số liệu và nhãn (10/12/2026)

Đã đọc toàn bộ 5 CSV 2017 ở trên và các prefix đầu của đủ 10 CSV 2018
(9 × 64 KiB và 1 × 256 KiB trước giải nén; chỉ giữ các dòng hoàn chỉnh).
Đây là kiểm đầu vào offline, không chạy mô hình hay chọn đặc trưng từ điểm test.

| Hạng mục | 2017 improved, toàn bộ | 2018 improved, prefix |
|---|---:|---:|
| Dòng đã đọc | 2.099.976 | 4.332 |
| Benign gốc | 1.582.566 | 4.332 |
| Attempted theo category | 11.979 | 0 |
| Attack theo quy tắc chính | 505.431 | 0 trong prefix |
| Nhãn trống, category sai kiểu, hoặc category lệch hậu tố Attempted | 0 | 0 |
| Giá trị không hữu hạn trong 15 cột dự kiến | 0 | 0 |
| Vi phạm std² ≈ variance, Bwd mean ≈ Bwd segment avg, Bwd mean × số gói Bwd ≈ tổng Bwd, hoặc packet mean > max | 0 | 0 |

Dùng `rtol=atol=1e-5` cho các phép kiểm gần bằng. Ngày cuối 2017
(`friday.csv`) có 547.557 dòng: 292.611 Normal sau gộp Attempted và
254.946 Attack. Không loại ngày theo chỉ số. Các prefix 2018 **toàn
Benign**; chưa xác minh Attempted/Attack thực tế trên 2018 và không dùng
prefix để ước lượng phân bố hoặc độ tin cậy. Chưa tải full 2018.

Có bằng chứng tốt hơn rằng hai bản improved dùng cùng **họ extractor
đã sửa**: [tài liệu nhóm tác giả](https://intrusion-detection.distrinet-research.be/CNS2022/Tools_Documentation.html),
91 cột cùng thứ tự và các kiểm định số trên. Không tìm được manifest
gắn chính xác build với từng archive. Ở [mã công khai đã ghim commit](https://github.com/GintsEngelen/CICFlowMeter/blob/4dd5319ad36457010d7a406505790b17a5828108/src/main/java/cic/cs/unb/ca/jnetpcap/BasicFlow.java),
kích thước dùng payload, variance và std cùng thống kê; subflow bytes
có mẫu số riêng. Không thay subflow bytes bằng tổng packet bytes: hai
đại lượng khác nhau trên 1.793.585 dòng Fwd và 1.768.062 dòng Bwd trong
2017. Công thức có `+1` từng thấy ở CSV gốc không khớp 1.797.675 dòng
2017 improved; `Average Packet Size` bằng `Packet Length Mean` trong
dung sai trên cả 2.099.976 dòng 2017 improved. Hai cột Init Window không
có sentinel `-1` trong phạm vi đã đọc; không mang giả định từ bản gốc sang.

**Chưa mở khóa scoring.** Trước khi train/chấm, cần đọc 2018 theo từng
member để kiểm nhãn và thống kê feature ngoài prefix, xác minh các cột
còn mơ hồ (hoặc khóa tập con có căn cứ), kiểm CRC theo member và lưu
manifest. Archive giải nén khoảng 36 GB, lớn hơn chỗ trống đã kiểm (~11 GiB);
đọc và tổng hợp theo luồng thay vì bung cả archive. Không có kết quả
FPR/FNR 2018 ở bước này và không thay checkpoint demo.

## Kết quả kiểm toàn bộ CICIDS2018 improved (10/12/2026)

Mốc prefix phía trên là lịch sử. Đã đọc đến EOF **10/10 CSV** của [archive
tác giả](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/),
kiểm CRC-32 ZIP từng member, đối chiếu `Content-Range` và `Last-Modified`
(`Mon, 03 Apr 2023 14:53:27 GMT`). Tổng payload nén
**10.426.849.559 byte**. Đã kiểm **63.195.145 dòng**; không giữ
bản giải nén và không tính SHA-256 toàn ZIP. CRC xác minh tính toàn vẹn
theo manifest ZIP, không xác minh độc lập nhãn gốc.

| Ngày | Dòng | Benign gốc | Attempted | Attack theo quy tắc chính | CRC-32 |
|---|---:|---:|---:|---:|---|
| 2018-02-14 | 5.898.350 | 5.610.799 | 193.354 | 94.197 | `af553b82` |
| 2018-02-15 | 5.410.102 | 5.372.471 | 6.581 | 31.050 | `8aec59d2` |
| 2018-02-16 | 7.390.266 | 5.481.500 | 105.606 | 1.803.160 | `e9afc9aa` |
| 2018-02-20 | 6.054.702 | 5.764.497 | 80 | 290.125 | `e0a48bbb` |
| 2018-02-21 | 6.962.593 | 5.878.399 | 171 | 1.084.023 | `d485a089` |
| 2018-02-22 | 6.071.153 | 6.070.945 | 83 | 125 | `41f6b62e` |
| 2018-02-23 | 5.976.481 | 5.976.251 | 72 | 158 | `04bf895f` |
| 2018-02-28 | 6.568.726 | 6.518.882 | 15 | 49.829 | `2d1fc1d0` |
| 2018-03-01 | 6.551.401 | 6.511.554 | 13 | 39.834 | `c7b771ed` |
| 2018-03-02 | 6.311.371 | 6.168.188 | 262 | 142.921 | `1ddc33bc` |
| **Tổng** | **63.195.145** | **59.353.486** | **306.237** | **3.535.422** | |

- Có 25 giá trị nhãn gốc phân biệt; không có nhãn trống,
  category không hợp lệ hoặc lệch với hậu tố Attempted. Mỗi ngày có cả
  hai lớp theo quy tắc chính, nhưng 22/02 và 23/02 chỉ có 125 và 158
  Attack. Khi chấm cần báo số mẫu và FPR/FNR riêng từng ngày, không chỉ
  số gộp. Theo quy tắc chính, Normal = Benign gốc + Attempted
  (**59.659.723 dòng**); kiểm độ nhạy bằng cách bỏ Attempted.
- 15 cột dự kiến không có giá trị không hữu hạn. Không thấy sentinel
  `-1` hay giá trị ngoài 0–65.535 ở hai Init Window. Không có vi phạm
  các kiểm std² ≈ variance, Bwd mean ≈ Bwd segment avg, Bwd mean × Bwd
  count ≈ total Bwd, mean ≤ max. Công thức có `+1` của bản gốc không khớp
  59.188.696 dòng. Subflow bytes khác tổng
  packet bytes ở 59.060.262 dòng Fwd và
  57.253.408 dòng Bwd; không quy đổi hai đại lượng.
- **Có căn cứ khóa tập con bảo thủ cho một phép thử thăm dò, chưa đủ
  xác nhận toàn bộ 15 đặc trưng tương đương.** Đề xuất chỉ khóa bảy cột
  chung: `Packet Length Std`, `Total Length of Bwd Packet`,
  `Bwd Packet Length Mean`, `Bwd Packet Length Max`,
  `Total Length of Fwd Packet`, `Packet Length Mean`, `Packet Length Max`.
  Bỏ cổng để tránh học dấu vết môi trường; bỏ Init Window và subflow để
  giảm phụ thuộc vào xử lý của extractor; bỏ variance, average packet
  size và Bwd segment avg để tránh tín hiệu dư hoặc khó đối chiếu. Các
  kiểm tính nhất quán không chứng minh cùng build extractor hay cùng phân bố.
- **Chưa train/chấm mô hình 15 đặc trưng của protocol này.** Phép thử riêng
  7 đặc trưng đã train/hiệu chỉnh trên CICIDS2017 improved và chấm đủ 10
  ngày CICIDS2018 improved; FPR gộp **0,0345%**, FNR **97,0894%**. Nếu tiếp
  tục protocol 15 đặc trưng, phải khóa danh sách cột, mapping nhãn và ngưỡng
  validation 2017 trước khi chấm; kết quả sẽ là phép thử ngoài nguồn bổ sung,
  không thay kết quả bắt buộc. Không dùng lại checkpoint demo. Xem
  [bảng và giới hạn của phép 7 đặc trưng](cicids-improved-transfer-full.md).
