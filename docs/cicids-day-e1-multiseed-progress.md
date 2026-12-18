# CICIDS-2017 capture-day E1: tiến độ ma trận nhiều seed

## Audit receipts hiện có

Audit ngày 19/12/2026 đã kiểm lại các checkpoint nhiều mô hình/seed thay vì
coi chúng là hoàn chỉnh theo tên thư mục. Runner ở commit
[`3a52bc3`](https://github.com/VietHann/xai-ids/tree/3a52bc3) được đối chiếu
theo SHA-256 trong manifest; cả tám CSV CICIDS local cũng khớp file hash đã
ghi. Ba manifest trong các thư mục seed 42, 43 và 44 partial giống nhau.

| Seed | Số lượt hợp lệ | Tình trạng |
|---:|---:|---|
| 42 | 28/28 | Đủ 7 mô hình × 4 ngày test |
| 43 | 28/28 | Đủ 7 mô hình × 4 ngày test |
| 44 | 2/28 | Chỉ AdaBoost và KNN trên ngày test Tuesday |
| 45 | 0/28 | Chưa chạy |
| 46 | 0/28 | Chưa chạy |
| **Tổng** | **58/140** | **Chưa hoàn thành** |

Machine-readable audit/metric summary nằm ở
[receipt](results/cicids-day-e1-multiseed-progress-20261219.json); 58 JSON run
receipts và manifest đã được lưu tại
[`results/cicids-day-e1-multiseed-progress-20261219/`](results/cicids-day-e1-multiseed-progress-20261219/).
Verifier từ chối ghép manifest khác nhau, dữ liệu đổi hash, source commit
khác, run-cell trùng hoặc JSON có sai seed/model/fold. Chạy lại audit bằng:

```sh
python3 scripts/audit_cicids_day_e1_partial.py \
  --checkpoint-dir .local/runs/cicids-day-e1-seed42-20261217 \
  --checkpoint-dir .local/runs/cicids-day-e1-seed43-20261217 \
  --checkpoint-dir .local/runs/cicids-day-e1-seed44-partial-20261217 \
  --raw-dir .local/data/cicids-2017 --source-revision 3a52bc3 \
  --out docs/results/cicids-day-e1-multiseed-progress-20261219.json \
  --publish-receipts-to docs/results/cicids-day-e1-multiseed-progress-20261219
```

## Kết quả chỉ để mô tả

Với seed 42–43, bốn ngày test có FNR rất khác nhau. Thứ Ba có 707 attack:
AdaBoost bỏ sót 100%, LightGBM 97,313%, DNN trung bình 58,982%. Thứ Tư có
72.959 attack: KNN bỏ sót 100%, Random Forest 99,950%, còn SVM 5,063% nhưng
FPR 1,128%. Thứ Năm chỉ có 174 attack; FNR AdaBoost 75,862%, LightGBM
77,586% và Random Forest 37,644%. Thứ Sáu có 3.460 attack; FNR của các mô
hình dao động từ 86,228% đến 88,699%. Hai ô thứ Ba seed 44 mới có thêm một
lượt; chúng không được dùng như kết quả ba-seed cho các ngày/mô hình khác.

Các số trên giữ cả kết quả bất lợi. FPR threshold được chọn trên validation
day với ngân sách 1%; một số FPR test vượt 1%. Bốn fold chia sẻ một phần
ngày train, vì vậy không gộp test rows thành ước lượng độc lập. Ngày test
đã được xem trong các lượt trước; đây là phân tích độ bền theo ngày, không
phải confirmatory holdout mới. Nó không thay E1 chính, không giải quyết
capture/session độc lập bên ngoài CICIDS và không làm thay đổi mẫu số 105.

## Tiếp tục

Giữ nguyên thư mục checkpoint cũ. Manifest ghi NumPy 2.4.6, pandas 2.2.3,
scikit-learn 1.6.1, LightGBM 4.6.0 và TensorFlow 2.21.0. Image local
`xai-ids:benchmark` được kiểm ngày 19/12 lại có NumPy 1.26.4, pandas 2.2.3,
scikit-learn 1.5.2, LightGBM 4.7.0 và TensorFlow 2.16.2; vì vậy không được
dùng image đó để tiếp tục manifest cũ. Manifest run cũ cũng không ghi phiên
bản Python, OS hay loại accelerator, nên không đủ chứng minh hai runtime
hoàn toàn giống nhau. Cần tạo môi trường phù hợp riêng hoặc bắt đầu một
manifest run mới rồi báo nhóm kết quả tách biệt; không trộn checkpoint giữa
các môi trường.

Cần hoàn thành các ô còn lại của seed 44 và đủ seed 45–46 trước khi báo mean
± SD năm seed. Colab CLI hiện có một assignment G4 `dnu-sepformer-acc2` ở
trạng thái idle; yêu cầu cấp G4, T4 và G4 qua Public API đều bị từ chối vì
assignment này vẫn giữ slot. Không dừng hoặc dùng runtime đó khi chưa được
cho phép. Ngày test đã xem vẫn phải được gọi là supplemental/descriptive.
