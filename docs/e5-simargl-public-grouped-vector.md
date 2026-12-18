# E5 · SIMARGL2021 grouped-vector Stage 1 census

**Trạng thái: hoàn tất, 5 model seeds (42–46).** Đây là E5 Stage 1 cho mẫu số E1 SIMARGL2021 public v1 `LABEL` hiện hành. Kết quả E5 SIMARGL cũ trên split đã loại conflict groups được giữ ở [báo cáo lịch sử](e5-simargl-public.md), không dùng làm kết quả chính.

## Phạm vi và kết quả

LightGBM gate dùng cùng split grouped-vector đã xác minh trong E1. Mỗi seed giải thích toàn bộ cảnh báo test bằng TreeSHAP trên raw margin và LIME xấp xỉ xác suất `P(Attack)`. Mỗi LIME dùng 512 hàng background train và 500 perturbation. Cùng cảnh báo có thể xuất hiện ở nhiều seed, nên tổng là số lượt giải thích, không phải số flow duy nhất.

| Chỉ số | Kết quả qua 5 seed |
|---|---:|
| Test rows mỗi seed | 380.959 |
| Alert được giải thích | 196.207 tổng; 39.241,4 ± 59,6 mỗi seed |
| FPR test | 0,9821% ± 0,0172% |
| FNR test | 0,01394% ± 0,00592% |
| F1 | 0,95480 ± 0,00075 |
| ROC-AUC / average precision | 0,999806 / 0,997964 |
| TreeSHAP latency | 1,366 ± 0,158 ms/alert |
| LIME R² trung bình theo seed | 0,1854 ± 0,0942 |
| LIME R² p50 trung bình theo seed | 0,2127 ± 0,1275 |
| LIME latency trung bình theo seed | 20,17 ± 0,73 ms/alert |
| Sai số cộng TreeSHAP lớn nhất | 1,21×10⁻¹³ |

Gate route trung bình 3.389 Normal false positives, 35.441 DoS và 411 Port Scanning mỗi seed. Support test lần lượt là 345.102 Normal, 35.442 DoS và 415 Port Scanning; do đó recall Port Scanning và các metric tổng hợp cần được đọc cùng support rất nhỏ của lớp này.

## Cách đọc kết quả

Ngưỡng từng seed được chọn trên validation với mục tiêu FPR tối đa 1%; các con số trên là test. TreeSHAP additivity kiểm tính nhất quán số học của attribution, không chứng minh fidelity. LIME có R² thấp và biến thiên đáng kể; không nên coi surrogate cục bộ là đại diện tốt cho mọi alert. Tập test đã được dùng cho E1/E5, đây không phải capture holdout mới. E5 không giải thích các mẫu gate bỏ sót.

Phép split grouped-vector giữ 2.773 vector-conflict groups cùng partition và không chia trùng feature hash giữa train/validation/test. Đây vẫn là split ngẫu nhiên theo vector, không theo capture/session/time; protocol cũng không dùng archive-wide nhãn để loại conflict groups trước split. SIMARGL2022 `ALERT` là nguồn khác và vẫn báo riêng.

## Bằng chứng có thể kiểm

- [E1 grouped-vector protocol, bảng và giới hạn](simargl-public-grouped-vector.md)
- [Summary, manifest, seed receipts và artifact receipt](results/e5-stage1-lime/simargl2021-grouped-vector/)
- [Runner đóng gói và kiểm receipts](../scripts/package_e5_simargl_grouped.py)

Các gzip per-alert đầy đủ và archive Colab vẫn ở `.local/runs/`; repo công khai chỉ lưu aggregates/receipts, không chứa hàng giải thích từng flow.
