# E5: KernelSHAP full census cho cảnh báo Stage 2

## Câu hỏi và phạm vi

Phần bổ sung này xếp hạng đặc trưng bằng KernelSHAP trên toàn bộ hàng test
được frozen Stage 1 gate định tuyến cho mỗi model seed. Đây là lượt giải thích
offline của Stage 2, dùng lại Core bundles và test splits đã có; không train
lại model và không tạo holdout độc lập.

| Dataset | Seed | Alert được giải thích |
|---|---:|---:|
| NSL-KDD | 42–46 | 11.392 cho mỗi seed; 56.960 tổng |
| CICIDS-2017 | 42–46 | Toàn bộ alert theo gate từng seed; 129.023 tổng |

Số alert và thứ hạng theo seed/lớp được lưu trong
[per-seed.csv](results/e5-kernelshap-census/per-seed.csv) và
[per-class.csv](results/e5-kernelshap-census/per-class.csv). Manifest chứa
hash của từng run receipt, bundle, prepared split, source và CSV:
[manifest.json](results/e5-kernelshap-census/manifest.json).

## Phương pháp

- KernelSHAP chạy 256 masks với seed thuật toán 42 cho mỗi alert.
- Background cố định gồm 12 hàng train; đặc trưng one-hot được nhóm theo
  schema đã dùng ở audit KernelSHAP trước.
- Đầu ra được giải thích là xác suất TabNet có điều kiện cho lớp attack mà
  chính model dự đoán. Ranking top-5 được tính riêng theo predicted class và
  model seed.
- Độ ổn định theo budget/seed vẫn được đánh giá trên mẫu phân tầng chung đã
  báo cáo trong [NSL](nsl-stage2-kernelshap.md) và
  [CICIDS](cicids-stage2-kernelshap.md). Full census chỉ đo cấu hình 256
  masks/seed 42 để kiểm soát thời gian chạy.
- Mỗi receipt kiểm đủ route rows của frozen gate, bundle/checkpoint, split,
  source fingerprint, support từng nhãn và KernelSHAP additivity.
- `elapsed_seconds` trong CSV là thời gian vòng xử lý toàn bộ hàng sau khi
  model/background đã chuẩn bị; không gồm đóng gói, upload hay load/setup.
  p50/p95 là thời gian gọi KernelSHAP mỗi alert, không phải latency đầu-cuối
  của Core/SOC.

## Kết quả đã xác minh

Đủ **10/10 run receipts** cho hai dataset × năm seed; bảng tổng hợp có 10 dòng
per-seed và 50 dòng per-class. Generator xác minh route-row hash với gate,
checkpoint/bundle hash, prepared split, background train và source code trước
khi tạo artifacts.

| Dataset | Alert theo gate | p50/alert trên T4 | p95/alert | Max additivity error |
|---|---:|---:|---:|---:|
| NSL-KDD | 11.392 mỗi seed; 56.960 tổng | 78,43–79,19 ms | 117,66–119,40 ms | 6,67×10⁻¹⁶ |
| CICIDS-2017 | 25.766–25.881 mỗi seed; 129.023 tổng | 73,53–74,86 ms | 112,20–113,61 ms | 7,77×10⁻¹⁶ |

Ở CICIDS, predicted-class support cũng đổi theo seed: DoS/DDoS 21.607–21.972,
PortScan 446–1.582, Brute Force 297–1.572, Web Attack 122–1.422, Bot
537–865, và Infiltration 219–1.159. True-label support của Infiltration trong
route chỉ là 11 dòng mỗi seed; predicted-class support ở trên là một thống kê
khác. Đọc chi tiết top-5 theo từng seed trong CSV, không gộp thành một ranking
chung.

## Đọc kết quả

Đọc từng seed riêng. Gate định tuyến số hàng khác nhau và model dự đoán lớp
attack khác nhau giữa seed, vì vậy không gộp attribution như thể các seed đã
giải thích cùng một tập hàng. Bảng per-class ghi rõ support; lớp có support
nhỏ cho thứ hạng kém ổn định và không nên diễn giải như kết luận tổng quát.
Additivity nhỏ xác nhận phép cộng của attribution theo đầu ra đã chọn, không
xác nhận fidelity với dữ liệu thật.

## Giới hạn

- Đây vẫn là test split đã dùng cho thí nghiệm trước, không phải capture hay
  holdout độc lập.
- Full coverage không chứng minh giải thích trung thành, nhân quả, giữ được
  cấu trúc flow mạng, hoặc hữu ích cho analyst/SOC.
- Mỗi alert chỉ có một budget và một seed KernelSHAP; stability chỉ có ở mẫu
  phân tầng riêng.
- Colab dùng Python 3.13 và scikit-learn 1.6.1 trong khi bundle ghi nhận
  LabelEncoder từ scikit-learn 1.5.2. Receipt giữ fingerprint và cảnh báo
  version mismatch này; cần môi trường tương thích nếu tái lập yêu cầu cùng
  phiên bản serialization.
- Raw vector attribution theo từng hàng không được đưa vào repo; artifacts
  lưu ranking tổng hợp, support, metric, provenance và hash.

## Tái lập

Xem [runbook Colab](colab-gpu.md#kernelshap-full-census). Script tổng hợp
kiểm receipt và Core bundles trước khi tạo lại bảng; run receipts và source
fingerprints được xác nhận trong manifest.
