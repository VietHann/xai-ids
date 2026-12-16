# P0 đa lớp: lượt chạy hiện tại

**Ngày hoàn tất: 15/12/2026.** Đây là lượt chạy P0 mới theo protocol hiện tại, không phải khôi phục các kết quả lịch sử từ notebook bàn giao. Nó hoàn tất ma trận 7 mô hình × 5 seed × 3 bộ dữ liệu (105 runs) trên prepared splits đã lưu và băm. Báo cáo không gộp SIMARGL2022.

## Protocol và bằng chứng

- Protocol: `p0-multiclass-current-prepared-v2`; seeds 42–46; mô hình `ada`, `knn`, `mlp`, `rf`, `dnn`, `lgbm`, `svm`. Mỗi run lưu metrics validation/test, dự đoán test, model, log và receipt.
- Dùng đúng các `X_train`, `X_val`, `X_test` và nhãn đã chuẩn bị riêng cho từng bộ. Không fit preprocessing/resampling mới trong P0; không chọn mô hình hoặc ngưỡng bằng test. Validation được dùng cho lựa chọn/early stopping mà runner hỗ trợ. Test chỉ để đánh giá sau cùng.
- AdaBoost dùng SAMME, 100 decision stumps mặc định, learning rate 0,5, không class weight. Các mô hình khác dùng recipe trong `Framework/All_models.py`; runner giới hạn tối đa 30 epoch và patience 5 cho mô hình có early stopping. `max_epochs` không có nghĩa mọi model đều chạy neural network.
- Chạy trên Colab T4 GPU để giảm tải local. T4 được dùng cho TensorFlow DNN; các model còn lại không mặc nhiên chạy GPU. Session đã dừng sau khi tải kết quả về.
- Đã xác minh 35 receipt mỗi dataset (105 tổng): protocol/run identity, hash input và code khớp manifest; SHA-256 của metrics, model và test prediction khớp receipt. Bundle mỗi bộ có `summary.csv`, `classes.csv`, manifest và thư mục artifact từng run.
- Đối chiếu độc lập lại trên máy local ngày 16/12/2026: SHA-256 của cả ba archive `.tar.gz` khớp `provenance.json`; 105/105 receipt khớp run identity và SHA-256 metrics/model/test prediction. Các code hash ghi trong provenance cũng có phiên bản lịch sử khớp trong Git/source snapshots. Archive và model nhị phân vẫn nằm trong `.local/runs/`, không đưa vào gói kết quả.
- Bảng tổng hợp: [42 dòng summary validation/test](results/p0-current-v2/summary.csv), [210 dòng mean metrics theo lớp kèm support](results/p0-current-v2/classes.csv), [210 dòng metric từng seed](results/p0-current-v2/per-seed.csv), [1.050 dòng per-seed/per-class](results/p0-current-v2/per-seed-classes.csv), [5.810 ô confusion matrix dạng tidy CSV](results/p0-current-v2/confusion-matrices.csv), và [provenance/SHA-256](results/p0-current-v2/provenance.json). Archive gốc và model/checkpoint nằm trong `.local/runs/` trên máy chạy; không đưa raw data hay model nhị phân lên Git.
- [Biểu đồ test macro-F1 ± SD](results/p0-current-v2/figures/macro-f1-test.png); confusion matrix chuẩn hóa theo hàng, trung bình 5 seed: [NSL-KDD](results/p0-current-v2/figures/confusion-test-nsl-kdd.png), [CICIDS-2017](results/p0-current-v2/figures/confusion-test-cicids-2017.png), [SIMARGL2021](results/p0-current-v2/figures/confusion-test-simargl2021.png). Mỗi figure cũng có SVG/PDF. Confusion matrices từng seed vẫn có trong CSV.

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
| SIMARGL2021 public v1 | KNN | 0,9553 ± 0,0000 | 0,9800 ± 0,0000 | 0,9989 |

Đây là lựa chọn theo bảng test để mô tả kết quả đã thấy, không phải khuyến nghị chọn model triển khai. Toàn bộ 21 model-dataset test rows cùng metric FPR/FNR, MCC, thời gian train/inference nằm trong CSV summary.

### Lớp hiếm và giới hạn diễn giải

- NSL-KDD test có U2R support 67 và R2L 2.885. U2R recall của 7 model trải từ 0 đến 0,4716; R2L từ 0,0021 đến 0,1573. DNN là tốt nhất về macro-F1 nhưng vẫn bỏ sót hơn nửa U2R.
- CICIDS test có support PortScan 671, Brute Force 212, Web Attack 41, Bot 235 và Infiltration 11. AdaBoost recall bằng 0 ở các lớp này; các model khác có mức recall dao động rộng. Infiltration 11 mẫu không đủ cho kết luận ổn định.
- SIMARGL test có 299 Port Scanning vector. Port Scanning recall dao động từ 0 đến 0,9398 giữa các model; accuracy gần 1 không đồng nghĩa bắt được lớp này.
- Độ lệch chuẩn bằng 0 ở một số model phản ánh cùng kết quả qua seed trên split/prepared inputs này; không được diễn giải thành bất định tổng quát bằng 0.

## Nguồn và phạm vi

SIMARGL dùng archive public SIMARGL2021 v1 với nhãn `LABEL`, theo quyết định của người dùng giữ nguồn này trong mẫu số nghiệm thu và báo SIMARGL2022 riêng. Curation loại các nhóm vector có xung đột nhãn sau khi xét nhãn toàn archive trước split; đánh giá là trên vector duy nhất sau curation, không theo tần suất raw rows. Split P0 là random row/vector split hiện có, không phải capture holdout. Support validation/test SIMARGL lần lượt là Normal 114.693 / 344.078, Denial of Service 11.632 / 34.897, Port Scanning 100 / 299. Không gộp với SIMARGL2022 sensor `ALERT` hoặc với E1 nhị phân.

Các bộ còn lại cũng dùng prepared random splits của dự án: NSL-KDD với 5 lớp; CICIDS-2017 với 7 lớp và test Infiltration support 11. CICIDS split theo dòng không phải split giữ ngày/capture. Đọc support và từng lớp từ `classes.csv` trước khi diễn giải macro metric.

## Kết luận P0

Ma trận **P0 rerun hiện tại đã hoàn thành** và có receipt/hash cho đủ 105 lượt. Nó lấp khoảng trống vận hành của baseline đa lớp hiện tại với phạm vi, nguồn, split và protocol được ghi rõ. **P0 lịch sử bàn giao vẫn không được xác minh**: artifact cũ thiếu run logs đủ chuẩn và notebook có vấn đề đã nêu trong [audit bàn giao](p0-evidence-audit.md). Không thay thế hoặc sửa số liệu lịch sử bằng kết quả mới. P0 cũng không chứng minh tổng quát hóa độc lập theo capture và không thay E1, E2/E3 hay các đánh giá XAI.

Để kiểm artifact đã tải về trên máy chạy, xem `.local/runs/p0-multiclass-v2-{nsl,cicids,simargl}.tar.gz`; provenance công khai của các bundle được ghi trong [manifest tổng hợp](results/p0-current-v2/provenance.json). Prepared data/model/archive bị loại khỏi Git để tránh đẩy dữ liệu hoặc model nhị phân.
