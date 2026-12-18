# CICIDS-2017 capture-day E1: 5-seed ma trận hoàn tất

## Trạng thái và provenance

Bản audit ngày 19/12/2026 xác minh **140/140 lượt** (7 mô hình × 5 seed × 4 ngày test). Seed 42–43 được kế thừa từ receipt đã lưu; 26 ô còn thiếu của seed 44–46 được chạy tiếp sau khi tạo runtime khớp các phiên bản package ghi trong manifest. Tất cả 140 receipt đã được gom vào một thư mục mới; các checkpoint trước và audit partial 58/140 vẫn được giữ nguyên.

| Seed | Lượt đã xác minh |
|---:|---:|
| 42 | 28/28 |
| 43 | 28/28 |
| 44 | 28/28 |
| 45 | 28/28 |
| 46 | 28/28 |
| **Tổng** | **140/140** |

Aggregate hash-bound theo manifest, raw CSV và source revision nằm ở [receipt](results/cicids-day-e1-multiseed-complete-20261219.json). Có 140 JSON run receipts cùng manifest tại [thư mục kết quả](results/cicids-day-e1-multiseed-complete-20261219/). Verifier kiểm source SHA tại commit `3a52bc3`, đủ tám raw CSV và SHA-256, danh tính seed/model/fold, supports, metric hữu hạn, cell trùng và tổng số 140. Lệnh tái chạy audit:

```sh
python3 scripts/audit_cicids_day_e1_partial.py \
  --checkpoint-dir .local/runs/cicids-day-e1-seeds42-46-resume-20261219 \
  --raw-dir .local/data/cicids-2017 --source-revision 3a52bc3 \
  --out docs/results/cicids-day-e1-multiseed-complete-20261219.json \
  --publish-receipts-to docs/results/cicids-day-e1-multiseed-complete-20261219
```

## Kết quả theo ngày

Threshold được chọn riêng trên validation day với ngân sách FPR 1%; số dưới đây là FNR test, mean ± SD qua năm seed. Test supports giống nhau qua seed cho từng ngày.

| Ngày test | Attack support | Kết quả đáng chú ý |
|---|---:|---|
| Tuesday | 707 (Brute Force) | AdaBoost và SVM bỏ sót 100%; KNN 98,161%; Random Forest 97,511% ± 0,215; LightGBM 97,284% ± 0,253. MLP 51,655% ± 43,166 và DNN 51,570% ± 43,118 biến thiên mạnh theo seed. |
| Wednesday | 72.959 (DoS/DDoS) | KNN bỏ sót 100%, Random Forest 99,952% ± 0,007, LightGBM 95,438% ± 9,943. DNN 5,359% ± 1,286 và SVM 5,063% phát hiện nhiều hơn nhưng FPR test của SVM là 1,128%. |
| Thursday | 174 (138 Web Attack, 36 Infiltration) | FNR dao động lớn: Random Forest 47,241% ± 18,108 đến KNN 94,828%; FPR test của một số mô hình vượt 1%. Support nhỏ nên mỗi lỗi đổi FNR khoảng 0,575 điểm phần trăm. |
| Friday | 3.460 (DoS/DDoS, PortScan, Bot) | FNR của các mô hình nằm khoảng 86,272–88,699%; không có baseline nào kiểm soát được bỏ sót trên ngày này. |

FPR test có thể cao hơn mức 1% đã chọn trên validation. Kết quả mô tả nhạy cảm với ngày thu thập và lớp tấn công; không có pooling các fold vì tập train chia sẻ ngày. Các capture-day đã được xem trong run trước, vì vậy đây không phải holdout confirmatory mới. Bổ sung này **không thay đổi mẫu số E1 chính 105 lượt** và không chứng minh khả năng tổng quát hóa sang capture/session độc lập.

## Môi trường chạy bổ sung

Run seed 44–46 dùng image `xai-ids:cicids-day-e1-pinned` (image ID `sha256:0cf82577ca5627d80af8de2b4616d471d9a8be355b821493e38d137b5f06274d`), Linux amd64, Python 3.12.16, PyTorch 2.14.1 CPU, NumPy 2.4.6, pandas 2.2.3, scikit-learn 1.6.1, LightGBM 4.6.0 và TensorFlow 2.21.0; `pip check` sạch. Máy không có CUDA. Recipe và lockfile tái lập nằm tại [Dockerfile](../Dockerfile.local), [lockfile](../requirements-cicids-day-e1-lock.txt) và target `cicids-day` của `scripts/local.sh`. Container giới hạn 2 vCPU/7 GiB. Tổng `train_time_s` đã ghi trong 140 receipt là 3,61 giờ; đây là tổng thời gian fit cộng dồn, không phải thời gian tường.

Manifest lịch sử chỉ lưu các phiên bản package chính và thiếu Python patch version, OS image, accelerator/runtime đầy đủ. Do đó môi trường mới khớp các package được manifest khóa và có recipe đầy đủ cho phần chạy tiếp, nhưng không thể khẳng định bitwise runtime parity với môi trường đã tạo seed 42–43. Các checkpoint được xác minh theo contract manifest cũ; giới hạn provenance này vẫn cần giữ khi trích dẫn.
