# E3: mặc định và ngưỡng theo ngân sách báo giả

Trang này so trên mô hình của lượt 09/12/2026. Bảng E3 hiện hành lấy từ [lượt 22/12/2026](results/colab-full-replay-20261222.md), số TabNet khác.

Bảng E3 trước chỉ trả lời **ở cùng mục tiêu FPR trên validation**. Với
chính các mô hình và split đó, cách quyết định mặc định có thể cho thứ
hạng khác. Đây là phép tính lại từ artifact đã có, không train hay chọn
ngưỡng mới, không phải thí nghiệm CICIDS2018.

## Hai cách ra quyết định

- **Mặc định:** mô hình một tầng lấy argmax trên toàn bộ lớp, kể cả Normal.
  Đây **không** phải ngưỡng 0,5 trên tổng xác suất Attack. Hệ hai tầng
  dùng cổng nhị phân `p_attack >= 0.5`; nếu qua cổng, lấy lớp Attack có
  xác suất tầng 2 cao nhất. Argmax hòa lấy chỉ số đầu tiên trong thứ tự
  nhãn đã lưu.
- **Theo ngân sách:** lấy đúng ngưỡng đã khóa trên validation ở E3 gốc,
  mục tiêu FPR 1%; không ép FPR trên test bằng nhau. Mô hình một tầng
  dùng `1-p_normal` ở cổng và xếp hạng trong các lớp Attack khi qua cổng.
  Cả hai hệ hai tầng dùng chung điểm và ngưỡng Stage 1 của từng seed.
- NSL: validation 12.598 (6.735 Normal, 5.863 Attack); test chính thức
  22.544 (9.711 Normal, 12.833 Attack). CICIDS: validation 92.592
  (84.862 Normal, 7.730 Attack); test 277.776 (254.587 Normal, 23.189
  Attack), **chia ngẫu nhiên theo dòng**, không đại diện holdout theo ngày.
  Từng seed dùng cùng support; không cộng mẫu giữa các seed.

## Test: trung bình theo 5 seed (42–46)

Mỗi ô: **mặc định → theo ngân sách**. Macro-F1 kèm SD mẫu theo seed trên
cùng split, không phải khoảng tin cậy theo nguồn. FPR chia cho số Normal,
FNR chia cho số Attack; gán nhầm loại sau khi qua cổng không tính là FNR.

| Bộ | Hệ thống | FPR (%) | FNR (%) | Macro-F1 (mean ± SD) |
|---|---|---:|---:|---:|
| NSL-KDD | LightGBM một tầng | 2.883 → 4.129 | 37.256 → 17.673 | 0.5750 ± 0.0000 → 0.7106 ± 0.0000 |
| NSL-KDD | TabNet một tầng | 3.763 → 4.092 | 36.422 → 34.692 | 0.4997 ± 0.0166 → 0.5131 ± 0.0266 |
| NSL-KDD | Hai tầng, LightGBM tầng 2 | 2.832 → 8.444 | 35.627 → 17.619 | 0.5575 ± 0.0000 → 0.6753 ± 0.0000 |
| NSL-KDD | Hai tầng, TabNet + k-Means SMOTE | 2.832 → 8.444 | 35.627 → 17.619 | 0.5394 ± 0.0198 → 0.6188 ± 0.0534 |
| CICIDS-2017 | LightGBM một tầng | 0.149 → 0.990 | 0.146 → 0.008 | 0.8929 ± 0.0110 → 0.6447 ± 0.0093 |
| CICIDS-2017 | TabNet một tầng | 0.061 → 0.949 | 7.098 → 4.168 | 0.2832 ± 0.0003 → 0.3258 ± 0.0175 |
| CICIDS-2017 | Hai tầng, LightGBM tầng 2 | 0.138 → 1.028 | 0.147 → 0.008 | 0.9095 ± 0.0047 → 0.6000 ± 0.0030 |
| CICIDS-2017 | Hai tầng, TabNet + k-Means SMOTE | 0.138 → 1.028 | 0.147 → 0.008 | 0.6656 ± 0.0344 → 0.5283 ± 0.0309 |

**Điểm cần nói khi bảo vệ:** trên CICIDS chia dòng, hai tầng với *LightGBM
tầng 2* cao hơn LightGBM một tầng ở quyết định mặc định, nhưng thấp hơn ở
chính sách ngân sách; kiến trúc đề xuất *TabNet tầng 2* thấp hơn LightGBM
một tầng ở cả hai chính sách về macro-F1. Trên NSL, giảm bỏ sót bằng
chính sách ngân sách phải đánh đổi bằng nhiều báo giả hơn. Không chọn
lại chính sách từ test và gọi đó là xác nhận độc lập.

## Kiểm chứng và chạy lại

[CSV 160 dòng](results/e3-native/metrics.csv): 2 bộ × 4 hệ × 5 seed ×
2 split × 2 chính sách, mỗi dòng chứa số mẫu, ma trận nhầm lẫn nhị
phân, số gán sai loại Attack, FPR, FNR, macro-F1, MCC và quy tắc. Mã
[replay](../Framework/e3_native_replay.py) kiểm SHA-256 các split,
điểm dự đoán và checkpoint dựa trên **[manifest E3 đã công bố](results/e3-matched/audit.json)**,
rồi áp dụng đúng ngưỡng [đã lưu](results/e3-matched/metrics.csv).
Chỉ dùng dữ liệu/model cục bộ tin cậy; repo không chứa các artifact lớn.
Không trộn artifact từ lần train khác, ngay cả khi cùng seed.

Đã tái tạo chính xác số đếm của **80** dòng matched validation/test,
**40** ma trận nhầm lẫn multiclass matched test và **40** ma trận mặc
định của hai mô hình một tầng từ log gốc. Các chỉ số liên tục được kiểm
sai số tuyệt đối ≤ 1e-10. Tất cả là replay của cùng mẫu, không thay
cho đánh giá chuyển nguồn hay chỉ tiêu E6/XAI.

Tại thư mục repo, sau khi có các artifact E2/E3 đúng manifest:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python Framework/e3_native_replay.py \
  --nsl-data "$NSL_PREPARED" --cicids-data "$CIC_PREPARED" \
  --runs "$E3_RUN_ROOT" --e2 "$E2_RUN_ROOT" --out /tmp/e3-native-paired.csv
```

Dùng tên output chưa tồn tại. Các cột `tn/fp/fn/tp` gộp tất cả dạng
Attack thành một lớp; `macro_f1` và `mcc` dùng toàn bộ taxonomy
(5 lớp NSL, 7 lớp CICIDS). [Bảng E3 matched gốc](e3-matched-results.md).
