# E1 CICIDS2017: 35 lượt trên split không cắt dòng

Đã chạy đủ 7 mô hình tầng 1 × 5 seed (42–46) với cùng **555.550 dòng train, 92.592 validation và 277.776 test**. Tổng 925.918 dòng sau lọc và bỏ trùng trên tập đặc trưng đã chọn. Tất cả các lượt đều dùng toàn bộ ba split; đây không phải số dòng thô ban đầu, cũng không phải bộ CICIDS cải tiến dùng để chuyển nguồn.

## Kết quả theo mô hình

Xếp theo **FNR trung bình trên validation** (thứ tự chữ cái nếu hòa), không chọn mô hình theo test. Mọi tỷ lệ là trung bình của năm seed; độ lệch chuẩn (SD) tính trên cùng một split. FP là số dòng Normal bị báo nhầm, FN là số dòng Attack bị bỏ qua.

| Mô hình | FNR validation | FPR test (trung bình ± SD) | FNR test (trung bình ± SD) | F1 test | AUC-ROC test | Số seed có FPR test ≤ 1% |
|---|---:|---:|---:|---:|---:|---:|
| lgbm | 0,0155% | 1,0281% ± 0,0192% | 0,0078% ± 0,0036% | 0,94654 | 0,99998 | 0/5 |
| rf | 0,0233% | 0,9863% ± 0,0086% | 0,0155% ± 0,0039% | 0,94856 | 0,99995 | 5/5 |
| ada | 0,0906% | 0,9855% ± 0,0000% | 0,0561% ± 0,0000% | 0,94840 | 0,99994 | 5/5 |
| knn | 1,0608% | 0,4560% ± 0,0000% | 0,9918% ± 0,0000% | 0,97060 | 0,99457 | 5/5 |
| dnn | 1,3273% | 0,9923% ± 0,0256% | 1,2351% ± 0,2169% | 0,94215 | 0,99928 | 4/5 |
| mlp | 1,5679% | 0,9907% ± 0,0433% | 1,4843% ± 0,1036% | 0,94097 | 0,99877 | 3/5 |
| svm | 6,4554% | 1,0425% ± 0,0000% | 6,4168% ± 0,0000% | 0,91288 | 0,97302 | 0/5 |

Theo quy tắc xếp trên, **lgbm** có FNR validation trung bình thấp nhất (có thể đồng hạng); trên test nhóm này có FPR 1,0281%, FNR 0,0078%. **13/35 lượt có FPR test vượt 1%** dù không lượt nào vượt 1% trên validation. Không chọn lại ngưỡng theo test.

Ví dụ LightGBM seed 42: validation 846 FP/84.862 Normal; test 2.640 FP/254.587 Normal và 2 FN/23.189 Attack. [Số đếm của từng seed, ngưỡng, average precision (AP), thời gian](results/e1-cic-uncapped/runs.json) và [bảng đầy đủ, cả SD](results/e1-cic-uncapped/summary.csv).

## Phạm vi và cách đọc

- 8 CSV CICIDS2017, 15 cột đầu vào đã chọn, không oversampling; cùng split phân tầng theo dòng và cùng mẫu test ở cả 35 lượt. Normal/Attack thực tế: train 509.171/46.379, validation 84.862/7.730, test 254.587/23.189. Không nhân số mẫu test lên 5 để suy ra độ tin cậy.
- Mỗi lượt chọn ngưỡng thấp nhất đáp ứng ngân sách FPR ≤ 1% trên validation và khóa lại trước khi đánh giá test. Tối đa 30 epoch, patience 5 cho MLP/DNN. LightGBM có chế độ dừng riêng (tối đa 1.000 cây, patience 50), dùng tối đa 200.000 dòng để xác định biên histogram; không giới hạn kích thước split huấn luyện. RF bootstrap theo cây; SVM hiệu chỉnh trong ba fold của tập train. Số đo thời gian là CPU tại máy thử, không phải cam kết độ trễ.
- Đếm theo giá trị chính xác của toàn bộ 15 đặc trưng float32 sau tiền xử lý (chuẩn hóa hai cách biểu diễn số 0): 7.352/277.776 dòng test có vector từng xuất hiện ở train; 363 dòng test có ít nhất một dòng train trùng vector nhưng khác nhãn nhị phân. Validation tương ứng 2.414/92.592 và 130. Không loại các dòng này hoặc dùng chúng để điều chỉnh ngưỡng. Một vector chưa thấy cũng chưa chứng minh độc lập theo capture. Đây là so sánh trong cùng phân phối chia dòng; [kết quả giữ ngày](cicids-day-baselines.md) và [chuyển nguồn 2017 → 2018](cicids-improved-transfer-full.md) trả lời câu hỏi khác. Không dùng điểm cao trên split này để cam kết hiệu quả phát hiện lưu lượng mới.
- [E1 trên NSL đầy đủ](e1-nsl-full.md) và [pilot ba bộ](e1-stage1-pilot.md) được báo riêng. Bảng này hoàn thành phần E1 của split CICIDS2017; không khôi phục kết quả P0 bàn giao hay giải quyết nguồn SIMARGL sensor.

### Kiểm tra độ nhạy với feature liên quan offload

FlowLint đánh dấu `Max Packet Length > 1514` ở 67,01% DoS Hulk và 63,54% DDoS so với 9,64% BENIGN trên bộ CSV local. Vì đặc trưng này nằm trong top-15 E1, đã chạy thêm LightGBM 5 seed trên đúng split với ngưỡng validation cố định. Bỏ riêng `Max Packet Length` gần như không đổi kết quả (FNR test **0,0078%**, AUC **0,999983**); bỏ toàn bộ nhóm packet-size/byte còn ba cột destination port và initial TCP windows, FNR là **0,0448%**, AUC **0,999868**. Đây là sensitivity analysis, không thay bảng chính và không phải capture holdout. Nguồn CSV khác hash với bộ FlowLint paper, nên audit local được ghi exploratory. Xem [protocol, kiểm định nguồn và artifacts](cicids-flowlint-sensitivity.md).

## Tái lập

Kiểm SHA-256 của bảy tệp prepared với [manifest nguồn](results/e1-pilot/cic-full-manifest.json), xác nhận đúng commit [da90716](https://github.com/VietHann/xai-ids/tree/da90716dc2fe519932236f77638b1d6b0d3fdea0). Trong môi trường đã cài phụ thuộc, chạy từ gốc repo với thư mục output mới. Chọn affinity CPU phù hợp với máy; trong đợt đo, cả cây tiến trình chỉ được dùng bốn CPU, một seed đang chạy tại mỗi thời điểm. Không thêm tham số `--max-*-rows`.

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 LOKY_MAX_CPU_COUNT=4 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=1 taskset -c 0-3 python Framework/e1_matrix.py --cicids-2017 "$CIC_PREPARED" --out e1-cic-uncapped --models lgbm svm rf mlp dnn ada knn --seeds 42 43 44 45 46 --sample-seed 42 --max-fpr 0.01 --max-epochs 30 --patience 5
```

Chạy lại **đúng cùng lệnh** để tiếp tục từ các lượt đã ghi; ngắt giữa một lượt thì lượt đó phải chạy lại. Số đếm FP/FN, support, tỷ lệ và toàn bộ cột mean/SD ở bảng CSV đã được đối chiếu từ 35 receipt. Không có dữ liệu theo dòng, trọng số mô hình hoặc xác suất từng flow trong các tệp công bố.
