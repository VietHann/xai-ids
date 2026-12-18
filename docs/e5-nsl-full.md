# E5: kiểm mọi cảnh báo KDDTest+ ở seed 42

Kết quả ban đầu ở trang này được giữ làm hồ sơ seed 42. Phép full census
đã mở rộng đủ seed 42–46; xem [bảng E5 NSL-KDD đa seed](e5-nsl-full-multiseed.md)
để đối chiếu 56.960 alert và độ biến thiên LIME/Stage 2. E5 full CICIDS
hiện vẫn chỉ seed 42.

Giữ bundle tin cậy từ [Core NSL](core-nsl-reproduce.md), ngưỡng xác định
trên validation, và dùng toàn bộ **22.544 dòng KDDTest+** (không lấy mẫu).
Đối chiếu hash file chuẩn, chuẩn bị và model, cùng quyết định gate đã lưu.
Dòng không qua gate không được giải thích bởi E5.

Với **mọi cảnh báo**, chạy TreeSHAP raw margin ở tầng 1, masks và LIME cho
lớp TabNet dự đoán ở tầng 2. LIME dùng 500 perturbations mỗi alert, nền
512 dòng train thật không resample, top 8; không bật tùy chọn LIME tầng 1
hoặc KernelSHAP offline. Cùng cấu hình mặc định E5, thay vì dùng
`--max-explained` của demo. Seed LIME từng đoạn là seed model cộng vị trí
bắt đầu; do đó phải giữ cùng kích thước đoạn để tái lập chính xác.

Runner Linux chia đoạn liên tiếp 256 dòng; không cân bằng hoặc bỏ dòng.
Mỗi đoạn kiểm từng vị trí qua gate, số giải thích và lớp mục tiêu. Checkpoint
ghi atomically, chỉ giữ số đếm, trị lỗi SHAP lớn nhất và các giá trị thời
gian/R² **đã sắp độc lập và không giữ thứ tự alert** để tính percentile
chính xác. Không lưu hàng đặc trưng, ID hay attribution của từng cảnh báo.
Nếu ngắt, dùng lại cấu hình và thư mục checkpoint cùng manifest. Không tạo
báo cáo hoàn tất nếu thiếu một đoạn hoặc số đếm không khớp.

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  python Framework/e5_full_nsl.py --bundle ./nsl-bundle \
    --official-test /path/to/KDDTest+.txt --work ./e5-nsl-local \
    --shard-rows 256 --threads 2
```

Có thể thêm `--max-seconds 240` để dừng giữa đoạn rồi chạy lại cùng lệnh.
Dữ liệu riêng và checkpoint cục bộ không đưa lên repo. Chỉ
`full-summary.json` là báo cáo tổng hợp không chứa bản ghi theo cảnh báo.

## Kết quả đã kiểm trên CPU, 2 luồng

| Chỉ số | Kết quả |
|---|---:|
| Dòng KDDTest+ đã chấm | 22.544 |
| Qua gate / không qua | 11.392 / 11.152 |
| Có đủ ba phần giải thích trên các cảnh báo | 11.392/11.392 |
| LIME R² hữu hạn / thiếu | 11.392 / 0 |
| LIME R² p50 / p95 | 0,121 / 0,351 |
| LIME mỗi alert p50 / p95, chỉ lời gọi giải thích | 28,3 / 36,6 ms |
| Sai số cộng TreeSHAP lớn nhất | 4,17 × 10⁻¹⁴ |

Đủ 89 đoạn liên tục sau khi resume. Tổng thời gian các đoạn khoảng 360
giây, không gồm phần gián đoạn giữa hai lượt, kiểm provenance ban đầu,
xuất báo cáo hoặc mở trang; không phải thời gian production. Lần này không
đo latency p95 toàn pipeline. **134 test tự động đạt.**

Có giải thích cho tất cả cảnh báo không nghĩa các cảnh báo đều đúng hoặc
surrogate giải thích sát. R² trung vị thấp dù không thiếu báo cáo; không
dùng LIME như bằng chứng nguyên nhân. Phần không qua gate gồm cả mẫu mà
IDS bỏ sót. Các nhóm trong
[JSON tổng hợp](results/e5-nsl-full.json) là nhãn do TabNet dự đoán, không
phải nhãn thật hoặc support lớp. Kết quả mới hơn gồm [E5 NSL 5 seed](e5-nsl-full-multiseed.md),
[E5 CICIDS seed 42 receipt cũ](e5-cicids-full.md) · [báo cáo CICIDS 5 seed](e5-cicids-full-multiseed.md)
và [TreeSHAP Stage 1 SIMARGL grouped-vector đủ 5 seed](e5-simargl-public-grouped-vector.md).
Các lượt bổ sung không làm E6 hoàn tất.
