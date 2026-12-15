# E1 SIMARGL2022 v1: holdout theo ngày capture

**Kết quả riêng, 35/35 lượt hoàn tất ngày 15/12/2026.** Ma trận này chạy
trên sensor H2020 SIMARGL2022 v1, schema `ALERT`, theo quyết định báo riêng
của người dùng. Không cộng vào mẫu số E1 chính trên SIMARGL2021 public v1
(`LABEL`) và không gộp hai phiên bản.

## Giao thức và phạm vi

Archive nguồn có SHA-256
`de5be9bf4f830472b829fc506769c14acc669c3d8a3e320e07f0363e5fc33a1a`.
Preprocessor dùng bộ top, 18 đặc trưng sau one-hot, `MaxAbsScaler`, không
oversample. Capture ngày 15–18/03/2022 thuộc train, 19/03 validation,
20/03 test; Malware ngày 25/03 được loại khỏi bài toán ba lớp. Tất cả 7 mô
hình × seed 42–46 được chạy trên split đầy đủ, không giới hạn số dòng; ngưỡng
được chọn trên validation với ngân sách FPR 1%.

| Split | Normal | DoS | Port Scanning | Tổng |
|---|---:|---:|---:|---:|
| Train | 1.822.385 | 7.677 | 156 | 1.830.218 |
| Validation sau loại vector trùng giữa split | 165.238 | 0 | 15 | 165.253 |
| Test sau loại vector trùng giữa split | 68.683 | 0 | 14 | 68.697 |

Holdout validation/test không còn mẫu DoS. Test chỉ có 14 vector Port
Scanning; FNR thay đổi theo bước 1/14 = 7,14 điểm phần trăm. Vì vậy các con
số dưới đây mô tả đúng tập đã chấm nhưng chưa đủ để kết luận chuyển capture
ổn định hoặc hiệu năng với DoS.

## Kết quả trên test

Giá trị là trung bình ± độ lệch chuẩn giữa 5 seed. FNR chỉ tính trên 14
vector Port Scanning; DoS có support bằng 0 nên FNR không xác định.

| Mô hình | FPR (%) | Port Scanning FNR (%) | Average precision | Train (giây) | Inference test (giây) |
|---|---:|---:|---:|---:|---:|
| AdaBoost | 1,529 ± 0,000 | 100,00 ± 0,00 | 0,0010 ± 0,0000 | 17,1 ± 0,6 | 0,041 ± 0,005 |
| DNN | 1,179 ± 0,145 | 45,71 ± 14,81 | 0,0453 ± 0,0357 | 1.246 ± 397 | 0,081 ± 0,010 |
| KNN | 0,098 ± 0,000 | 0,00 ± 0,00 | 0,1807 ± 0,0000 | 0,103 ± 0,003 | 627,433 ± 2,217 |
| LightGBM | 1,378 ± 0,017 | 0,00 ± 0,00 | 0,2190 ± 0,0173 | 52,5 ± 3,8 | 0,728 ± 0,148 |
| MLP | 1,243 ± 0,143 | 68,57 ± 32,97 | 0,0067 ± 0,0037 | 514,6 ± 82,2 | 0,638 ± 0,358 |
| Random Forest | 1,431 ± 0,147 | 0,00 ± 0,00 | 0,1081 ± 0,0019 | 269,7 ± 3,2 | 1,137 ± 0,065 |
| Linear SVM | 0,898 ± 0,000 | 50,00 ± 0,00 | 0,0105 ± 0,0000 | 60,4 ± 0,8 | 0,091 ± 0,016 |

KNN bắt được cả 14 vector tấn công trong holdout này với FPR thấp, nhưng
inference trên 68.697 mẫu mất trung bình khoảng 627 giây. Random Forest và
LightGBM cũng bắt được 14/14, song FPR lần lượt khoảng 1,43% và 1,38% trên
capture ngày giữ riêng. Đây là các kết quả trên cùng một ngày với support
tấn công rất nhỏ; không chọn một mô hình làm kết luận tổng quát từ holdout
này. Average precision và precision bị chi phối bởi tỷ lệ lớp rất thấp.

## Artifact và tái lập

- [Manifest](results/e1-simargl2022-capture-day/manifest.json): băm đầu vào
  đã chuẩn bị và mã nguồn, 7 mô hình, 5 seed, cấu hình/ngưỡng.
- [Summary 5 seed](results/e1-simargl2022-capture-day/summary.csv) và
  [support theo lớp](results/e1-simargl2022-capture-day/classes.csv).
- Mỗi JSON và log của từng lượt nằm trong
  [`results/e1-simargl2022-capture-day/simargl2022/`](results/e1-simargl2022-capture-day/simargl2022/).
- Runtime Colab T4 và package versions nằm trong
  [colab-runtime.json](results/e1-simargl2022-capture-day/colab-runtime.json).
- Bundle Colab tải về có SHA-256
  `3641413b90bb91a50fa7a017a44cea0502400519d69448bab206cda6e4480e00`;
  bundle gồm kết quả cùng prepared split, được lưu riêng ngoài Git.

Kết quả này hoàn tất một phép kiểm holdout theo ngày trên nguồn sensor đã
xác minh. Nó không bổ sung DoS vào validation/test, không thay thế
SIMARGL2021 trong mẫu số nghiệm thu, và chưa phải đánh giá trên một capture
độc lập bên ngoài bộ SIMARGL2022.
