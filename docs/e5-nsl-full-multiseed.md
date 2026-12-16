# E5 đầy đủ trên NSL-KDD: năm seed

**Trạng thái: hoàn tất 5/5 seed, 14/12/2026.** Phép census chạy trên toàn bộ 22.544 dòng `KDDTest+` cho từng bundle seed 42–46. Mỗi cảnh báo qua gate nhận TreeSHAP raw margin ở Stage 1, cùng TabNet masks và LIME cho lớp TabNet dự đoán ở Stage 2. Stage 1 LIME `P(Attack)` được chạy bổ sung sau đó trên cùng split; kết quả và receipt riêng nằm trong [census Stage 1 LIME ba nguồn](e5-stage1-lime-full-census.md). E6 Stage 1 LIME trước đây chỉ dùng mẫu anchor, là thí nghiệm khác. Mọi seed có manifest xác thực bundle, mã, hash nguồn, shard và E1 receipt. Summary/checkpoint chi tiết nằm trong `.local/runs/`; repo chứa bảng số liệu tổng hợp tái sinh được bằng [JSON đa seed](results/e5-nsl-full-multiseed.json).

## Cấu hình và kiểm chứng

- Ngưỡng được chốt trên validation với mục tiêu FPR tối đa 1%; test không được dùng để chọn lại ngưỡng. Năm receipt E1/Core khớp cùng hash NSL train/test và prepared split. Runner kiểm E1 threshold/validation FPR/FNR, bundle SHA, hash mã, test confusion, routing và số alert trước khi tổng hợp.
- Mỗi seed có 89 shard liên tục, 256 dòng/shard; cùng cấu hình 512 dòng train thật làm background, top 8 đặc trưng và 500 perturbations LIME Stage 2 mỗi alert. Seed LIME là model seed cộng vị trí bắt đầu shard. Stage 1 LIME chưa chạy census ở bộ kết quả này.
- Checkpoint kiểm số dòng, số cảnh báo, target class, số lời giải thích, additivity TreeSHAP và metric LIME. Không ghi row ID, feature values hoặc attribution theo dòng vào Git.

## Kết quả theo seed

| Seed | Gate alerts / giải thích | End-to-end macro-F1 | LIME R² mean | LIME R² p50 / p95 | LIME ms p50 / p95 | SHAP additivity max |
|---:|---:|---:|---:|---:|---:|---:|
| 42 | 11.392 / 11.392 | 0,6255 | 0,1023 | 0,0711 / 0,3582 | 55,3 / 104,8 | 4,17×10⁻¹⁴ |
| 43 | 11.392 / 11.392 | 0,6471 | 0,1358 | 0,1667 / 0,2474 | 52,3 / 100,7 | 4,17×10⁻¹⁴ |
| 44 | 11.392 / 11.392 | 0,6823 | 0,4347 | 0,5376 / 0,6366 | 52,1 / 89,1 | 4,17×10⁻¹⁴ |
| 45 | 11.392 / 11.392 | 0,5427 | 0,3753 | 0,3966 / 0,4896 | 51,2 / 77,2 | 4,17×10⁻¹⁴ |
| 46 | 11.392 / 11.392 | 0,5859 | 0,1025 | 0,0348 / 0,3180 | 54,3 / 79,6 | 4,17×10⁻¹⁴ |

Mỗi seed bao phủ 22.544 dòng; cộng lại là **112.720 lượt dòng-seed** và **56.960/56.960 alert** được giải thích. LIME không có giá trị R² thiếu. Tầng 1 có cùng FPR test **8,444%** và FNR **17,619%** ở cả năm seed, dù mục tiêu validation là 1%; đây là hiệu năng gate trên test đã biết, không phải bảo đảm cho dữ liệu mới. End-to-end macro-F1 (gate + TabNet, trên toàn bộ test) trung bình **0,6167 ± 0,0541 SD**, khoảng **0,5427–0,6823**.

### Kết quả từng lớp

Precision/recall/F1 dưới đây là kết quả **end-to-end** trên 5 seed; mẫu chưa qua gate bị tính sai thành Normal. Support cố định theo `KDDTest+`; `missed at gate` là số attack bị tầng 1 bỏ sót (mean qua seed).

| Nhãn thật | Support | Precision mean ± SD | Recall mean ± SD | F1 mean ± SD | Missed at gate / seed |
|---|---:|---:|---:|---:|---:|
| Normal | 9.711 | 0,7973 ± 0,0000 | 0,9156 ± 0,0000 | 0,8523 ± 0,0000 | — |
| DoS | 7.460 | 0,9218 ± 0,0093 | 0,8512 ± 0,0128 | 0,8850 ± 0,0051 | 452 |
| Probe | 2.421 | 0,6499 ± 0,0374 | 0,8097 ± 0,0681 | 0,7207 ± 0,0480 | 25 |
| R2L | 2.885 | 0,5549 ± 0,1013 | 0,2408 ± 0,1007 | 0,3297 ± 0,1161 | 1.765 |
| U2R | 67 | 0,3397 ± 0,2795 | 0,3970 ± 0,1135 | 0,2958 ± 0,1699 | 19 |

Ma trận nhầm lẫn riêng của từng seed nằm trong JSON tại `seeds_detail[].test_confusion_matrix`; bảng thống kê precision/recall/F1 và ma trận có thể tái sinh bằng runner tổng hợp. Kết quả cho thấy R2L/U2R là điểm yếu rõ: R2L recall chỉ **0,2408 ± 0,1007** và trung bình 1.765/2.885 bị bỏ sót ở gate; U2R có support **67**, F1 **0,2958 ± 0,1699**. LIME class counts trong summary là *lớp dự đoán* của TabNet, không phải support hoặc số phát hiện đúng.

## Diễn giải

TreeSHAP đạt additivity số học tốt trên toàn bộ alert. Điều đó không khẳng định gate tốt: test vẫn có FPR/FNR cao. LIME R² cho dự đoán lớp của TabNet biến thiên rõ theo seed; trung bình năm p50 là **0,2414 ± 0,2174 SD**, min–max **0,0348–0,5376**. Vì vậy coverage đầy đủ không đồng nghĩa fidelity tốt. Không diễn giải attribution như quan hệ nhân quả.

Latency là thời gian riêng lời gọi giải thích LIME trên Docker CPU 2 luồng, không gồm khởi chạy tiến trình, verify/load bundle, nhận diện dòng hoặc trả toàn pipeline. Trung bình năm p50 theo seed là **53,0 ms** và năm p95 là **90,3 ms**; đây không phải SLA.

Các lượt dùng chung benchmark NSL-KDD và test split đã dùng trong E1. Đây là mở rộng phân tích đa seed, không phải test capture mới. E5 full CICIDS nay cũng có đủ 5 seed ([báo cáo](e5-cicids-full-multiseed.md)); E5 SIMARGL chỉ có TreeSHAP Stage 1 theo 5 seed. E6 hiện chưa hoàn chỉnh theo dataset/tầng/phương pháp.

## Chạy lại trên máy local

Bundles và dữ liệu ở `.local/` không đưa lên Git. Với bundle seed bất kỳ đã được dựng bằng `Framework/nsl_core.py train`, chạy:

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python Framework/e5_full_nsl.py \
  --bundle /work/nsl-seed43 --official-test /data/nsl-kdd/KDDTest+.txt \
  --work /work/e5-full-nsl-seed43 --shard-rows 256 --threads 2
```

Runner từ chối resume nếu bundle, mã nguồn hoặc cấu hình khác manifest; dùng đúng thư mục work để tiếp tục shard còn thiếu. Tái sinh báo cáo đã xác minh bằng:

```sh
scripts/local.sh run python Framework/e5_nsl_multiseed_report.py \
  --run-root /work --e1-root /work/e1-xai-stage1-nsl \
  --out /work/e5-nsl-full-multiseed.json
```
