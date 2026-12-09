# XAI-IDS · P4: kiểm định ngưỡng Stage 1
Thử nghiệm trên nhánh P4, phát triển từ commit `1fdba48f7c976d9aa14cf6eeefcb07fc534528a1`.
Không đổi LightGBM, TabNet, split đầu vào hay kiến trúc.

## Những gì đã làm
- Sửa trường hợp không có ngưỡng quan sát nào đạt ngân sách FPR validation: ghi `no_alert_within_budget` và tạm không phát alert, thay vì chọn ngưỡng vượt ngân sách. Ca này có FNR 100% và phải được báo rõ; không xem là mô hình tốt.
- Thêm lệnh `audit-thresholds`: chọn ngưỡng từ validation cho 6 mức FPR đã định, khóa ngưỡng trước khi tính test. Báo FP, FN, precision/recall, support và Wilson 95% giả định hàng độc lập; đây không phải bảo đảm trên capture hoặc khi triển khai.
- Audit xác minh hash dữ liệu/score validation và test để phát hiện ghép nhầm file cùng kích thước. Không thay thế kiểm tra provenance hoặc chống giả mạo.
- 59 test tự động qua; đã chạy lại lệnh hai tầng NSL-KDD từ đầu. Kết quả kiểm tra cục bộ; chưa phải benchmark nghiệm thu.

## Điểm vận hành đặt mục tiêu 1% trên validation
| Bộ dữ liệu | FPR validation | FPR test (FP/Normal) | FNR test (FN/Attack) |
|---|---:|---:|---:|
| NSL-KDD (official test) | 0.995% | 8.444% (820/9711) | 17.619% (2261/12833) |
| CICIDS-2017 (full, row split) | 0.997% | 1.037% (2640/254587) | 0.009% (2/23189) |
| SIMARGL-public (enriched sample) | 0.882% | 0.980% (10/1020) | 0.074% (3/4032) |

- NSL-KDD: thử mục tiêu 0% trên validation vẫn cho FPR test 2,708% và FNR test 38,611%; không dùng bảng test để đổi ngưỡng. Tất cả 6 mức đã thử đều trên 1% ở test NSL-KDD. Điều này không chứng minh mọi ngưỡng đều thất bại, mà cho thấy lựa chọn hiện tại không chuyển tốt sang split chuẩn.
- CICIDS-2017: đây là kiểm tra chia theo dòng, chưa chứng minh tổng quát qua ngày/capture.
- SIMARGL: mẫu chuyển định dạng, thay đổi tỷ lệ lớp, không phải kết quả toàn bộ.
- Chưa hoàn tất P4 về cờ low-confidence hay P5 về XAI. Việc tiếp theo: giữ capture ID bên ngoài features, lập nhóm test độc lập với train/validation, ghi rõ khi lớp vắng, và chạy so sánh với protocol hiện tại trước khi kết luận đạt 1%.

## Chạy lại từ thư mục gốc của repo
```sh
python -m pytest -q
python Framework/two_stage.py stage1 --data-dir PATH_TO_DATA --seed 42 --max-fpr 0.01 --out stage1-run
python Framework/two_stage.py audit-thresholds --data-dir PATH_TO_DATA --stage1-dir stage1-run --out audit.json
```
Không commit dữ liệu thô hay model. Mọi kết quả đều từ seed 42. Không dùng test đã xem để tinh chỉnh ngân sách.
