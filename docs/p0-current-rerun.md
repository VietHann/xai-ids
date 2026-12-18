# P0 đa lớp: lượt chạy hiện tại

**Cập nhật: 18/12/2026.** Đây là lượt chạy P0 mới theo protocol hiện tại, không phải khôi phục kết quả lịch sử từ notebook bàn giao. NSL-KDD và CICIDS-2017 giữ 70/70 run đã xác minh từ ma trận 15/12; SIMARGL2021 được thay bằng 35/35 run mới trên grouped-vector split. Kết quả SIMARGL cũ vẫn được giữ trong `p0-current-v2` để truy vết, nhưng không còn là kết quả P0 SIMARGL chính vì đã dùng split có chọn mẫu theo nhãn toàn archive. SIMARGL2022 không gộp vào đây.

## Cập nhật SIMARGL2021 P0

Rà soát phát hiện chuẩn bị SIMARGL P0 ban đầu loại 2.773 nhóm vector có nhãn xung đột bằng cách xét nhãn trên toàn archive trước khi chia tập. Việc này làm kết quả phụ thuộc lựa chọn mẫu có thông tin nhãn xuyên qua split, nên không dùng hàng SIMARGL cũ trong kết luận chính. Đã chạy lại cả 7 mô hình × 5 seed trên `grouped-vector-random-keep-label-conflicts`: giữ các cặp vector/nhãn xung đột và gom cùng feature hash vào một partition. Không có feature hash trùng giữa train/validation/test; preprocessing fit trên train. Đây vẫn là split ngẫu nhiên theo vector, không phải capture/session/time holdout.

Bundle Colab T4 gồm per-run model, test prediction, metrics, log và receipt được giữ ngoài Git tại `.local/runs/p0-simargl-grouped-output.tar.gz`. Runner P0 trên Docker local đã kiểm tra lại run identity cùng SHA-256 của metrics, model và dự đoán cho **35/35** run rồi dựng lại summary/classes. [Manifest](results/p0-simargl2021-grouped-v1/manifest.json), [receipt kiểm độc lập](results/p0-simargl2021-grouped-v1/verification-receipt.json), [summary](results/p0-simargl2021-grouped-v1/summary.csv) và [per-class](results/p0-simargl2021-grouped-v1/classes.csv) được lưu trong repo. Archive kết quả nén SHA-256 `cần cập nhật` và input/code hashes nằm trong receipt.

| Model | Macro-F1 test | Macro-AUC test | Accuracy | Port Scanning recall (support 415) |
|---|---:|---:|---:|---:|
| AdaBoost | 0,6092 ± 0,0000 | 0,9731 ± 0,0000 | 0,9733 | 0,0000 |
| KNN | **0,9016 ± 0,0000** | 0,9696 ± 0,0000 | 0,9966 | 0,6289 |
| MLP | 0,7004 ± 0,0241 | 0,9923 ± 0,0017 | 0,9946 | 0,0747 ± 0,0406 |
| Random Forest | 0,7370 ± 0,0015 | **0,9993 ± 0,0000** | 0,9914 | 0,9349 ± 0,0042 |
| DNN | 0,6204 ± 0,0195 | 0,9881 ± 0,0037 | 0,9183 | **0,9586 ± 0,0171** |
| LightGBM | 0,7559 ± 0,0033 | 0,9985 ± 0,0006 | 0,9931 | 0,9137 ± 0,0092 |
| Linear SVM | 0,5251 ± 0,0000 | 0,9204 ± 0,0000 | 0,9387 | 0,0000 |

Test support là Normal 345.102, DoS 35.442 và Port Scanning 415. Macro-F1 cao nhất ở KNN, trong khi DNN/Random Forest có Port Scanning recall cao hơn; không có một model thắng mọi metric. SD bằng 0 với các model xác định phản ánh cùng metric trên cùng split qua seed, không phải bất định tổng quát bằng 0. Xem bảng per-class để biết recall DoS, FPR/FNR và metric từng lớp.

## Protocol và bằng chứng

- Protocol: `p0-multiclass-current-prepared-v2`; seeds 42–46; mô hình `ada`, `knn`, `mlp`, `rf`, `dnn`, `lgbm`, `svm`. Mỗi run lưu metrics validation/test, dự đoán test, model, log và receipt.
- Dùng đúng các `X_train`, `X_val`, `X_test` và nhãn đã chuẩn bị riêng cho từng bộ. Không fit preprocessing/resampling mới trong P0; không chọn mô hình hoặc ngưỡng bằng test. Validation được dùng cho lựa chọn/early stopping mà runner hỗ trợ. Test chỉ để đánh giá sau cùng.
- AdaBoost dùng SAMME, 100 decision stumps mặc định, learning rate 0,5, không class weight. Các mô hình khác dùng recipe trong `Framework/All_models.py`; runner giới hạn tối đa 30 epoch và patience 5 cho mô hình có early stopping. `max_epochs` không có nghĩa mọi model đều chạy neural network.
- Chạy trên Colab T4 GPU để giảm tải local. T4 được dùng cho TensorFlow DNN; các model còn lại không mặc nhiên chạy GPU. Session đã dừng sau khi tải kết quả về.
- Bản P0 ngày 15/12 có 105/105 receipt; đối chiếu local ngày 16/12 xác nhận receipt/hash của bundle đó. Sau audit curation, chỉ 70 run NSL/CICIDS được giữ trong kết luận hiện hành; 35 run SIMARGL cũ vẫn nằm trong `p0-current-v2` để truy vết nhưng bị thay khỏi kết luận chính. Bundle SIMARGL grouped mới có 35/35 receipt độc lập đã được xác minh ngày 18/12.
- Bảng P0 ngày 15/12: [summary](results/p0-current-v2/summary.csv), [per-class](results/p0-current-v2/classes.csv), [per-seed](results/p0-current-v2/per-seed.csv), [per-seed/per-class](results/p0-current-v2/per-seed-classes.csv), [confusion matrices](results/p0-current-v2/confusion-matrices.csv) và [provenance](results/p0-current-v2/provenance.json). Các summary rows/figure SIMARGL trong bộ cũ chỉ để audit trail; metric hiện hành nằm trong bảng grouped-vector mới.
- [Biểu đồ test macro-F1 ± SD](results/p0-current-v2/figures/macro-f1-test.png); confusion matrix chuẩn hóa theo hàng, trung bình 5 seed: [NSL-KDD](results/p0-current-v2/figures/confusion-test-nsl-kdd.png), [CICIDS-2017](results/p0-current-v2/figures/confusion-test-cicids-2017.png). Figure SIMARGL trong thư mục cũ dùng split đã bị supersede. Confusion matrices cũ từng seed vẫn là bằng chứng truy vết.

Tái tạo biểu đồ từ CSV đã lưu (không train lại):

```sh
uv run --python 3.12 --with matplotlib==3.9.4 --with numpy==2.1.3 \
  python scripts/plot_p0_current.py
```

## Kết quả test

Macro-F1 và macro-AUC trình bày mean ± sample SD qua 5 seed. Accuracy để tham khảo; không dùng accuracy cao để che lỗi lớp hiếm.

| Dataset | Model có macro-F1 test cao nhất trong 7 model | Macro-F1 | Macro-AUC | Accuracy |
|---|---|---:|---:|---:|
| NSL-KDD | DNN | 0,6041 ± 0,0148 | 0,8871 ± 0,0167 | 0,7825 |
| CICIDS-2017 | LightGBM | 0,8929 ± 0,0110 | 0,9995 ± 0,0001 | 0,9985 |
| SIMARGL2021 public v1, grouped-vector | KNN | 0,9016 ± 0,0000 | 0,9696 ± 0,0000 | 0,9966 |

Đây là lựa chọn theo bảng test để mô tả kết quả đã thấy, không phải khuyến nghị chọn model triển khai. Toàn bộ 21 model-dataset test rows cùng metric FPR/FNR, MCC, thời gian train/inference nằm trong CSV summary.

### Lớp hiếm và giới hạn diễn giải

- NSL-KDD test có U2R support 67 và R2L 2.885. U2R recall của 7 model trải từ 0 đến 0,4716; R2L từ 0,0021 đến 0,1573. DNN là tốt nhất về macro-F1 nhưng vẫn bỏ sót hơn nửa U2R.
- CICIDS test có support PortScan 671, Brute Force 212, Web Attack 41, Bot 235 và Infiltration 11. AdaBoost recall bằng 0 ở các lớp này; các model khác có mức recall dao động rộng. Infiltration 11 mẫu không đủ cho kết luận ổn định.
- SIMARGL grouped-vector test có 415 Port Scanning pairs. Port Scanning recall dao động từ 0 đến 0,9586; macro-F1 cao nhất KNN không đồng nghĩa model đó bắt được nhiều Port Scanning nhất.
- Độ lệch chuẩn bằng 0 ở một số model phản ánh cùng kết quả qua seed trên split/prepared inputs này; không được diễn giải thành bất định tổng quát bằng 0.

## Nguồn và phạm vi

SIMARGL dùng archive public SIMARGL2021 v1 với nhãn `LABEL`, theo quyết định giữ nguồn này trong mẫu số; SIMARGL2022 được báo riêng. P0 grouped-vector giữ 2.773 nhóm feature vector có nhãn xung đột; tổng 1.269.840 cặp vector/nhãn, split train/validation/test lần lượt 761.896 / 126.985 / 380.959. Test support là Normal 345.102, DoS 35.442, Port Scanning 415. Split ngẫu nhiên theo vector, không phải capture holdout. Kết quả P0 này là đa lớp và không gộp SIMARGL2022 sensor `ALERT` hoặc với E1 nhị phân. Kết quả E1 35-run archive-wide-cured vẫn được giữ lịch sử; E1 SIMARGL2021 hiện hành là ma trận grouped-vector đã xác minh và thuộc mẫu số chính.

Các bộ còn lại cũng dùng prepared random splits của dự án: NSL-KDD với 5 lớp; CICIDS-2017 với 7 lớp và test Infiltration support 11. CICIDS split theo dòng không phải split giữ ngày/capture. Đọc support và từng lớp từ `classes.csv` trước khi diễn giải macro metric.

## Kết luận P0

P0 hiện có **70/70 receipt-verified NSL/CICIDS runs** trong ma trận 15/12 và **35/35 receipt-verified SIMARGL2021 grouped-vector runs**; SIMARGL P0 cũ bị thay khỏi kết luận chính sau khi phát hiện chọn mẫu theo nhãn archive-wide. **P0 lịch sử bàn giao vẫn không được xác minh**: artifact cũ thiếu run logs đủ chuẩn và notebook có vấn đề đã nêu trong [audit bàn giao](p0-evidence-audit.md). P0 không chứng minh tổng quát hóa độc lập theo capture và không thay E1, E2/E3 hay các đánh giá XAI.

Artifact NSL/CICIDS cũ nằm tại `.local/runs/p0-multiclass-v2-{nsl,cicids}.tar.gz`; bundle SIMARGL grouped-vector mới ở `.local/runs/p0-simargl-grouped-output.tar.gz`. Prepared data và model/archive bị loại khỏi Git; repo giữ bảng tổng hợp, manifest, receipt per-run hashes và giới hạn protocol.
