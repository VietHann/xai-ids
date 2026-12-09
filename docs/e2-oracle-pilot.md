# E2: đối chứng Stage 2 trên các mẫu tấn công thật (pilot)

Dùng seed 42–44 trên NSL-KDD (12.833 mẫu test thuộc 4 lớp tấn công) và seed
42 trên CICIDS-2017 (23.189 mẫu test thuộc 6 lớp, chia ngẫu nhiên theo dòng).
Dùng các split đã đóng băng, nhận dạng nhãn từ metadata, không resample
val/test. TabNet tối đa 5 epoch, patience 3; LightGBM attack-only dùng
class weights và early stopping mặc định. Đây là **oracle**: chỉ đo phân
loại loại tấn công trên mẫu thật, không đo bỏ sót do Stage 1 hoặc FPR.

| Cấu hình | NSL macro-F1 test (mean ± SD, 3 seed) | NSL recall R2L | NSL recall U2R | CICIDS macro-F1 (1 seed) |
|---|---:|---:|---:|---:|
| TabNet không resample | 0,5190 ± 0,0221 | 33,61% | 0,00% | 0,1624 |
| TabNet + SMOTE | 0,5653 ± 0,0460 | 45,47% | 55,22% | 0,7899 |
| TabNet + k-Means SMOTE | 0,6326 ± 0,0353 | 40,31% | 40,80% | 0,5376 |
| LightGBM attack-only, class weights | 0,7000 ± 0,0000 | 67,38% | 46,27% | 0,9815 |

- k-Means SMOTE tăng macro-F1 so với SMOTE trên NSL nhưng giảm recall R2L
  và U2R. U2R chỉ có 67 mẫu test; không tuyên bố phương pháp tốt hơn ở mọi lớp.
- CICIDS có fallback sang SMOTE ở Web Attack và Infiltration. Mô hình
  TabNet không resample đoán toàn DoS/DDoS trong pilot CICIDS, dù AUC cao;
  cần nhìn confusion matrix, không chỉ AUC. Kết quả chia từng dòng không
  suy ra chất lượng trên capture mới.
- Kiểm tra seed 42 trên train NSL: 15.367/112.569 (13,7%) mẫu tổng hợp
  SMOTE và 10.416/112.569 (9,3%) mẫu k-Means SMOTE có đặc trưng one-hot
  phân số. Đây là bằng chứng mẫu trong không gian feature không luôn hợp
  lệ theo schema, không phải bằng chứng leakage.
- Cùng số epoch không đồng nghĩa cùng số bước cập nhật: đã cân bằng có
  nhiều dòng hơn. Chưa đủ 5 seed mỗi bộ và chưa so trên capture độc lập;
  không dùng pilot để chốt đổi kiến trúc. E2 chính thức cần đánh giá đa seed,
  kiểm soát ngân sách học và báo support/confusions/fallback như bên dưới.

[Số liệu từng lượt và hash split](results/e2-oracle-pilot.json) ·
[Kiểm tra one-hot](results/e2-nsl-synthetic-onehot.json)

Dùng `Framework/stage2.py --data-dir DATA --model tabnet --resample none --seeds 42 43 44 --max-epochs 5 --patience 3` cho NSL, lặp lại với `smote`
và `kmeans_smote`; đối chứng `--model lgbm --resample none`. Với CICIDS
pilot dùng seed 42. Các lệnh chạy với `--output-dir` riêng từng cấu hình,
một model mỗi tiến trình. Không so ngưỡng hay chọn mô hình trên test.
