# Core: ưu tiên xem lại cảnh báo theo độ tin cậy tầng 2

Core cho NSL-KDD và CICIDS-2017 nay có tùy chọn `train --review-fraction`
để **đánh dấu** cảnh báo cần xem lại. Không hủy cảnh báo, đổi nhãn, tăng
ngưỡng phát hiện hoặc dùng hàng test để chọn cờ.

## Cách chạy

Thêm một trong ba mức `0.10`, `0.25`, `0.50` vào **lệnh train** của
[Core NSL](core-nsl-reproduce.md) hoặc [Core CICIDS](core-cicids-reproduce.md).
Ví dụ:

```bash
python Framework/nsl_core.py train --train-file "$NSL_TRAIN" --test-file "$NSL_TEST" \
  --seed 42 --review-fraction 0.10 --out "$NEW_NSL_BUNDLE"

python Framework/cic_core.py train --raw-dir "$CIC_FLOWS" \
  --seed 42 --review-fraction 0.10 --out "$NEW_CIC_BUNDLE"
```

Dùng lệnh `detect-and-explain` nguyên như cũ với bundle mới. Không có
option chọn lại cutoff trên batch đầu vào. Mức 10% là ngân sách xem lại
**trên các dòng validation qua cổng**, không phải FPR hoặc cam kết tỷ
lệ cảnh báo được gắn cờ trên mọi dữ liệu.

1. Dùng ngưỡng tầng 1 đã khóa và lấy **tất cả** hàng validation có
   `p_attack >= threshold`, kể cả báo giả. Không dùng nhãn để lọc.
2. Tính `q = max P(lớp Attack | đã qua cổng)` từ TabNet cho các dòng đó.
   Chọn cutoff lớn nhất quan sát được sao cho số hàng `q <= cutoff`
   không vượt `floor(fraction × số hàng qua cổng)`. Không xé nhóm bằng
   điểm nên số đánh dấu có thể thấp hơn ngân sách.
3. Schema bundle v2 lưu `review_policy.json` trong danh mục checksum;
   policy được ràng buộc với dataset, seed, model, label map, tập đặc trưng,
   transform, ngưỡng cổng, X_val và điểm cổng validation. Dùng bundle tin
   cậy tự dựng: checksum phát hiện sai lệch nhưng không phải chữ ký.

JSON ghi `review_policy`, `counts.flagged_for_review` và
`alerts[].low_stage2_confidence`; HTML hiển thị trạng thái, cutoff,
số đánh dấu và cờ theo cảnh báo. Ba trạng thái Core:

| Trạng thái | Ý nghĩa | Cờ, số đếm |
|---|---|---|
| `not_configured` | Bundle v1, gồm train không chỉ định tùy chọn | null, null |
| `no_eligible_cutoff` | Đã cấu hình nhưng không có cutoff thỏa tải validation, kể cả khi không có dòng qua cổng | false, 0 |
| `fitted` | Đã có cutoff hợp lệ | true nếu q ≤ cutoff, ngược lại false; đếm số true |

E5 độc lập vẫn phân biệt cutoff thủ công là `manual_cutoff`; đây không
phải policy của Core. Không ghi đè hoặc tự nâng cấp bundle cũ tại inference.

## Kiểm chứng từ dữ liệu thật, seed 42, mục tiêu 10%

| Bộ | Cùng checkpoint E4 đã lưu: flagged/routed, cutoff | Core train lại 1 luồng: flagged/routed, cutoff |
|---|---|---|
| NSL-KDD | 585/5.929; 0,997782289981842 | 472/5.929; 0,9991520643234253 |
| CICIDS-2017 | 857/8.575; 0,9088053703308105 | 857/8.575; 0,9604939222335815 |

Dòng cùng checkpoint khớp đúng lượt E4 ngày 09/12/2026
([bảng](results/e4-review/review-flag.csv)). Trang [E4](e4-review-flag.md)
hiện lấy số lượt 22/12/2026, cutoff khác.
Hai bundle mới được train từ tệp nguồn và tạo policy riêng; số liệu
khác lần huấn luyện trước không được gọi là tái lập *cùng checkpoint*.
Không hard-code cutoff của một seed vào model mới.

Kiểm thử CLI sau khi chuyển bundle sang thư mục khác: NSL **8 dòng → 4
cảnh báo, 1 gắn cờ**; CICIDS **512 dòng → 49 cảnh báo, 4 gắn cờ**. So với
cùng checkpoint nhưng tắt policy, ID/thứ tự từng cảnh báo, điểm hai tầng,
nhãn dự đoán và giải thích được yêu cầu đều khớp. Đã chạy CLI trên bundle
v1 của cả hai bộ; cờ vẫn null như dự kiến. Các batch kiểm chức năng này
không phải ước lượng tỷ lệ báo giả hay lợi ích xem lại trên nguồn mới.
