# Kiểm chuyển nguồn CICIDS: protocol trước thực nghiệm

**Chưa chấm test, không đổi mô hình demo.** Không nạp checkpoint 2017 hiện hữu
vào CSV 2018 gốc: [preflight](cicids-cross-version-preflight.md) chưa chứng
minh tương thích ngữ nghĩa cho 15 cột. Các kết quả 2017 chia dòng và giữ
ngày đã xem giữ nguyên làm đối chiếu, không dùng như test mới.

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
