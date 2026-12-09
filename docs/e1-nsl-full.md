# E1 trên NSL-KDD đầy đủ

35/35 lượt: 7 mô hình × seeds 42–46. Dùng toàn bộ 113.375 train, 12.598
validation và 22.544 dòng KDDTest+ chuẩn. Không giới hạn số dòng, không
oversample. Tối đa 30 epoch cho MLP/DNN, patience 5, ngân sách FPR 1%
trên validation. Dùng cùng ánh xạ Normal/Attack, split và feature cho mọi
mô hình; tham số mô hình dùng theo runner hiện có. Đây là E1 full-data riêng
NSL với giới hạn epoch đã công bố; chưa phải bảng E1 cuối cho cả ba bộ.

| Mô hình | FNR validation (mean) | FPR test (mean ± SD) | FNR test (mean ± SD) |
|---|---:|---:|---:|
| lgbm | 0.02% | 8.44% ± 0.00% | 17.62% ± 0.00% |
| rf | 0.02% | 7.70% ± 1.85% | 18.57% ± 0.38% |
| ada | 0.09% | 4.20% ± 0.01% | 18.93% ± 0.99% |
| dnn | 0.13% | 6.61% ± 1.92% | 27.78% ± 1.23% |
| knn | 0.14% | 3.20% ± 0.00% | 31.76% ± 0.00% |
| mlp | 0.23% | 7.42% ± 0.69% | 29.38% ± 1.31% |
| svm | 5.19% | 7.00% ± 0.00% | 39.82% ± 0.00% |

Sắp theo FNR validation, **không** chọn mô hình trên test. Mô hình đứng đầu
theo chỉ số validation này là `lgbm`. LightGBM đạt test FPR
**8.44%**, FNR **17.62%**.
Có **35/35** lượt vượt 1% FPR test; lượt có FPR test thấp nhất là
knn seed 42, FPR 3.20% và
FNR 31.76%. Đây là số mô tả chứ không phải cách
chọn cấu hình. SD chỉ phản ánh các seed trên cùng một split. Thời gian chạy
là số đo thăm dò trên CPU có giới hạn luồng, không dùng để xếp hạng GPU.

[Summary đầy đủ](results/e1-nsl-full/nsl-full-summary.csv) ·
[Từng lượt](results/e1-nsl-full/nsl-full-runs.csv) ·
[Manifest split và code](results/e1-nsl-full/nsl-full-manifest.json).

```sh
python Framework/e1_matrix.py --nsl-kdd PREPARED_NSL --out e1-nsl-full --max-epochs 30 --patience 5
```

Không dùng lại test này để chỉnh ngưỡng hoặc tuning rồi coi như tập mới.
Giữ kiến trúc nghiên cứu, cải thiện giao thức validation/kiểm định drift
và tiếp tục đối chứng E2/E3; chưa suy ra độ tin cậy trên lưu lượng mới.
