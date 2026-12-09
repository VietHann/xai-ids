# E1: luồng benchmark và kết quả pilot

Hoàn tất **105 lượt pilot có giới hạn**, chưa đánh dấu hoàn tất E1 chính thức.
Bảy mô hình, ba bộ, một split cố định mỗi bộ; seed huấn luyện 42–46. Giới hạn
16.000 dòng train, 4.000 validation, 8.000 test (SIMARGL dùng bộ mẫu từ bản
public chuyển schema). Chọn dòng bằng stratify theo nhãn nhị phân, dùng seed
lấy mẫu 42 giống nhau cho mọi mô hình/seed. MLP/DNN tối đa 12 epoch, patience
3. Ngân sách FPR validation 1%. Không oversampling. TensorFlow CPU 2.16.2,
LightGBM 4.7.0, scikit-learn 1.5.2, NumPy 1.26.4 trên Python 3.12.16.

## Kết quả chính
- **NSL-KDD:** tất cả 7 mô hình đều vượt 1% FPR trên mẫu của test chuẩn cho
  cả 5 seed. LightGBM có FNR validation thấp nhất trong pilot, nhưng test FPR
  **3,71%**, FNR **22,46%**. Không suy ra nó đáp ứng nghiệm thu hoặc giữ số đó
  khi huấn luyện trên toàn bộ tập.
- **CICIDS-2017:** chia ngẫu nhiên theo dòng cho số đẹp hơn: LightGBM test FPR
  **0,63%**, FNR **1,05%**; Random Forest **0,52% / 0,90%**. Không chọn RF
  dựa trên test. FNR 77,6% đến gần 100% khi giữ riêng ngày là một giao thức
  chẩn đoán khác, không so trực tiếp với bảng này.
- **SIMARGL:** LightGBM FPR **0,98%**, FNR **0,07%**, nhưng chỉ trên mẫu
  chuyển schema/rút gọn; không diễn giải như kết quả toàn bộ SIMARGL.
- Độ lệch chuẩn theo seed đo độ biến thiên khi cùng split; không phải độ
  bất định khi chuyển capture. Seed không làm thay đổi mọi estimator.

[Theo từng lượt](results/e1-pilot/runs.csv) · [NSL](results/e1-pilot/nsl-summary.csv)
· [CICIDS](results/e1-pilot/cic-full-summary.csv) · [SIMARGL](results/e1-pilot/sim-summary.csv)

## E3: kiểm tra nhanh trên NSL đầy đủ, không phải bảng E3 cuối
Chọn riêng ngưỡng nhị phân cho từng cấu hình để cùng nhắm 1% trên validation;
single-stage dùng 1 - P(Normal), chọn nhãn tấn công lớn nhất nếu qua ngưỡng.
Seed 42, TabNet 3 epoch. LightGBM đa lớp là đối chứng thăm dò, chưa được chọn
là baseline cuối theo E1. FPR trên test không bằng nhau.

| Hệ thống | FPR test | FNR test | Macro-F1 đa lớp |
|---|---:|---:|---:|
| LightGBM → TabNet k-Means SMOTE | 8,44% | 17,62% | 0,6176 |
| TabNet một tầng k-Means SMOTE | 2,97% | 37,60% | 0,5368 |
| LightGBM một tầng, không resample | 4,13% | 17,67% | 0,7106 |

[Kết quả và hash split](results/e3-nsl-pilot.json). Chưa có bằng chứng hai tầng
tốt hơn; không dùng số test thăm dò để tinh chỉnh rồi báo lại như test mới.

## Chạy lại
Chuẩn bị các thư mục split có `meta.json` và không resample. Chạy với
môi trường phù hợp, giới hạn thread khi chạy CPU. Bỏ các `--max-*-rows` để
chạy toàn bộ split; không ghi đè thư mục pilot.

```sh
python Framework/e1_matrix.py \
  --nsl-kdd PATH_NSL --cicids-2017 PATH_CIC --simargl2021 PATH_SIM --out e1-pilot \
  --max-train-rows 16000 --max-validation-rows 4000 --max-test-rows 8000 \
  --max-epochs 12 --patience 3
```

Matrix mặc định chạy 5 seed và 7 mô hình. Có manifest dữ liệu/mã/cấu hình
để chạy tiếp các lượt còn thiếu; không trộn cấu hình khác nhau. Mỗi lượt
ghi JSON và log; summary dùng độ lệch chuẩn mẫu. 64 test tự động đạt.
Xem [ma trận nghiệm thu E1–E6](experiment-plan.md).
