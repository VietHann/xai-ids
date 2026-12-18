# CICIDS-2017 theo ngày: ba đối chứng Stage 1

Đây là mở rộng kiểm tra độ lệch phân phối của [bản LightGBM ban đầu](cicids-day-holdout.md),
không phải hoàn tất E1 7 mô hình × 5 seed. Chạy nguyên cấu hình trong E1:
LightGBM, AdaBoost cây sâu tối đa 3 và Linear SVM có hiệu chỉnh sigmoid
chỉ từ train. Không chỉnh riêng mô hình theo kết quả test.

Đây là giao thức cũ 12 lượt trên seed 42, không phải ma trận 7 mô hình × 5
seed. Phép mở rộng capture-day đã hoàn thành 140/140 run qua năm seed;
xem [audit capture-day nhiều seed](cicids-day-e1-multiseed-progress.md) và
[receipt đầy đủ](results/cicids-day-e1-multiseed-complete-20261219.json).
Không gộp hai giao thức hoặc gọi phần mở rộng là holdout độc lập.

- Đủ 8 CSV; không giới hạn số dòng sau lọc và bỏ trùng. Giữ nguyên 15 cột,
  nhãn gộp, bốn cặp ngày validation/test và ba ngày train trong mỗi lượt.
  Đây là độ bền khi đổi ngày, **không** phải đánh giá theo thứ tự thời gian.
- MaxAbsScaler fit chỉ trên train. Mỗi estimator chọn ngưỡng trên ngày
  validation theo FPR ≤1%, rồi áp nguyên ngưỡng trên ngày test; báo cả FPR
  và FNR với tử/mẫu. So sánh không ép FPR **test** bằng nhau.
- Độ nhạy loại vector test đã có hash trong train/validation, không đổi
  ngưỡng. “Nhãn đã thấy” chỉ nghĩa là **nhãn gộp** có trong train; không
  khẳng định cùng mẫu hay cùng cơ chế tấn công.
- Bốn lượt dùng chung một phần ngày train. Tổng theo nhãn bên dưới là
  số dòng qua bốn test-day, không phải bốn ước lượng độc lập và không thay
  thế bảng từng ngày.

## Chạy lại

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 LOKY_MAX_CPU_COUNT=2 \
  python CICIDS-2017/capture_audit.py --raw-dir /path/to/eight-csvs \
    --seed 42 --max-fpr 0.01 --model lgbm --model ada --model svm \
    --checkpoint-dir /tmp/cicids-day-checkpoints \
    --out /tmp/cicids-day-baselines.json
```

Dùng scikit-learn 1.5.2 và LightGBM 4.7.0 như phiên bản ghi trong JSON.
Giữ nguyên phiên bản sklearn để tránh thay mặc định thuật toán AdaBoost.

Nếu phiên chạy bị ngắt, dùng lại cùng lệnh để đọc các fold đã hoàn thành.
Chỉ dùng thư mục checkpoint do mình tạo, một tiến trình mỗi thư mục.
Chương trình từ chối resume nếu dữ liệu, mã, seed hoặc phiên bản đổi.

## Kết quả: 12/12 lượt, seed 42

Đã đọc 2.830.743 dòng nguồn qua 8 CSV; còn 980.783 dòng sau lọc và
bỏ trùng **trong từng ngày**, trước bước bỏ trùng riêng của train ghép.
SHA-256 và số liệu từng lượt ở [JSON tổng hợp](results/cicids-day-baselines.json).
Các giá trị “1.000%” validation trong bảng là giá trị làm tròn; toàn bộ
12 giá trị gốc không vượt 1%. Bốn dòng LightGBM tái lập chính xác TP, TN,
FP và FN trên cả validation lẫn test so với lần kiểm trước.

| Mô hình | Test | FPR val | FPR test (FP/Normal) | FNR test (FN/Attack) | FNR vector chưa thấy (FN/Attack) |
|---|---|---:|---:|---:|---:|
| LightGBM | Ba | 0.998% | 0.709% (1,246/175,718) | 97.313% (688/707) | 97.585% (687/704) |
| AdaBoost | Ba | 0.990% | 0.906% (1,592/175,718) | 19.661% (139/707) | 19.460% (137/704) |
| Linear SVM | Ba | 0.999% | 1.131% (1,988/175,718) | 100.000% (707/707) | 100.000% (704/704) |
| LightGBM | Tư | 0.690% | 0.027% (48/175,992) | 99.996% (72,956/72,959) | 99.996% (72,941/72,944) |
| AdaBoost | Tư | 0.948% | 0.026% (46/175,992) | 99.922% (72,902/72,959) | 99.927% (72,891/72,944) |
| Linear SVM | Tư | 1.000% | 1.128% (1,985/175,992) | 5.063% (3,694/72,959) | 5.044% (3,679/72,944) |
| LightGBM | Năm | 0.638% | 0.804% (1,277/158,925) | 77.586% (135/174) | 79.290% (134/169) |
| AdaBoost | Năm | 0.837% | 0.791% (1,257/158,925) | 82.759% (144/174) | 84.615% (143/169) |
| Linear SVM | Năm | 1.000% | 1.052% (1,672/158,925) | 91.379% (159/174) | 91.124% (154/169) |
| LightGBM | Sáu | 1.000% | 0.582% (1,038/178,428) | 86.763% (3,002/3,460) | 82.381% (2,048/2,486) |
| AdaBoost | Sáu | 0.990% | 0.957% (1,707/178,428) | 87.168% (3,016/3,460) | 82.462% (2,050/2,486) |
| Linear SVM | Sáu | 1.000% | 0.629% (1,123/178,428) | 87.399% (3,024/3,460) | 82.462% (2,050/2,486) |

| Mô hình | Nhãn gộp có trong train (FN/Attack) | Nhãn gộp vắng trong train (FN/Attack) |
|---|---:|---:|
| LightGBM | 99.417% (72,969/73,397) | 97.668% (3,812/3,903) |
| AdaBoost | 99.343% (72,915/73,397) | 84.192% (3,286/3,903) |
| Linear SVM | 5.067% (3,719/73,397) | 99.026% (3,865/3,903) |

## Điều có thể kết luận

- LightGBM và AdaBoost cùng đạt FPR test dưới 1% cả bốn ngày, nhưng
  mỗi mô hình bỏ sót rất nhiều ở ít nhất ba ngày. AdaBoost giảm FNR từ
  97,3% xuống 19,7% vào thứ Ba với FPR 0,906%; lợi thế đó không chuyển
  sang các ngày còn lại.
- Linear SVM giảm FNR thứ Tư từ gần 100% xuống 5,06%, nhưng FPR test lên
  1,128%, vượt 1%, và SVM vẫn bỏ sót 100% vào thứ Ba. Vì FPR test không
  ngang nhau, không suy ra SVM tốt hơn ở cùng FPR. Lượt thứ Tư có 72.959
  dòng attack và tất cả mang nhãn gộp có trong train; nó chi phối cột
  “nhãn có trong train” khi gộp số dòng.
- Loại vector test có hash đã thấy không đảo chiều các khác biệt lớn trên.
  Nhãn hoặc vector trùng hoàn toàn không giải thích hết độ lệch. Kết quả
  là bằng chứng cần đánh giá **cả FPR và FNR trên ngày giữ riêng**, không
  dùng split theo dòng để làm bằng chứng triển khai.
- Chưa chọn mô hình hoặc ngưỡng mới từ các ngày test đã xem. Muốn kiểm
  chứng cấu hình tiếp theo cần dành validation theo nhóm/ngày và một
  tập chưa xem, xác định trước mức bỏ sót chấp nhận được. Đây mới là
  Stage 1, chưa xác nhận mô hình hai tầng hay E5/E6 trên CICIDS.

**102 test phần mềm đạt**, gồm kiểm split, đếm các nhóm nhãn và resume.

## Hỗ trợ mở rộng ma trận nhiều mô hình/seed

Runner nay chấp nhận đủ bảy model E1 và có thể chạy từng seed trong một
lần gọi trong khi giữ manifest khai báo đủ năm seed. Cách này giúp đóng gói
checkpoint theo seed trước khi tiếp tục, rồi chạy lại lệnh đầy đủ để lắp
aggregate từ checkpoint. Ví dụ bên dưới là **giao thức chạy**, chưa phải kết
quả đã hoàn tất; nó không làm thay đổi 12/12 lượt ở bảng trên hay mẫu số E1.

```sh
python CICIDS-2017/capture_audit.py \
  --raw-dir /path/to/eight-csvs --seeds 42 43 44 45 46 --run-seeds 42 \
  --max-fpr 0.01 --max-epochs 30 --patience 5 \
  --model ada --model knn --model mlp --model rf --model dnn --model lgbm --model svm \
  --checkpoint-dir /path/to/cicids-day-checkpoints --out /tmp/seed42.json
# Archive/download the completed rows; repeat with --run-seeds 43, ..., 46.
# Omit --run-seeds on the final invocation to assemble all cached seed rows.
python CICIDS-2017/capture_audit.py \
  --raw-dir /path/to/eight-csvs --seeds 42 43 44 45 46 \
  --max-fpr 0.01 --max-epochs 30 --patience 5 \
  --model ada --model knn --model mlp --model rf --model dnn --model lgbm --model svm \
  --checkpoint-dir /path/to/cicids-day-checkpoints --out /tmp/cicids-day-e1.json
```

Mỗi lần gọi phải dùng cùng dữ liệu, phiên bản runtime, mô hình, ngưỡng và
ngân sách epoch/patience để manifest không đổi. `--run-seeds` chỉ chia cách
thực thi, không thay split hay quy tắc chọn threshold. Nếu khôi phục checkpoint
từ code cũ hơn, lưu riêng manifest gốc và ghi rõ hash code thay đổi; không
ghi đè provenance lịch sử bằng manifest mới.
