# E5: kiểm toàn bộ cảnh báo CICIDS-2017

Trang này giữ receipt và mô tả lần census seed 42 ban đầu. Đã mở rộng lên đủ năm seed, kiểm manifest/shard và per-class tại [báo cáo E5 đa seed](e5-cicids-full-multiseed.md).

Xác minh một seed mô hình (42) trên [bundle mới dựng từ 8 CSV gốc](core-cicids-reproduce.md).
Dùng toàn bộ 277.776 dòng test theo **split theo dòng**, không phải giữ
riêng ngày/capture và không phải CICIDS 2018. Input benchmark, artifact
và cutoff kiểm bằng hash; không chọn lại ngưỡng hay mẫu để giải thích.

Giải thích tất cả dòng qua gate bằng TreeSHAP raw margin, TabNet Masks
và LIME lớp TabNet đã dự đoán. Dùng nền 512 dòng train thật không
resample, 500 perturbations/alert, top 8. Dòng không qua gate không giải
thích, kể cả các tấn công bị bỏ sót. Các dòng kiểm bao phủ gồm cả báo giả;
không đánh đồng có lời giải thích với cảnh báo đúng, fidelity hoặc nguyên nhân.

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  python Framework/e5_full_cic.py --bundle ./cic-bundle \
    --raw-dir /path/to/8-cicids2017-csvs --work ./e5-cic-local \
    --shard-rows 2048 --threads 2
```

Runner Linux kiểm hồ sơ đầu vào, dùng khối 2.048 dòng (khối cuối ngắn hơn),
ghi checkpoint atomically và chỉ tổng hợp khi đủ các khối. Có thể dùng
`--max-seconds 210` để dừng giữa khối rồi chạy tiếp cùng lệnh. Tính R² và
thời gian từ thống kê không giữ thứ tự/bản ghi từng cảnh báo. Chỉ công bố
`full-summary.json` đã tổng hợp; giữ checkpoint cục bộ.

## Kết quả đã kiểm: CPU, 2 luồng

| Chỉ số | Kết quả |
|---|---:|
| Dòng test đã chấm | 277.776 |
| Qua gate / không qua | 25.827 / 251.949 |
| Cảnh báo có đủ cả ba phương pháp | **25.827/25.827** |
| LIME R² hữu hạn / thiếu | 25.827 / 0 |
| LIME R² p50 / p95 | 0,206 / 0,259 |
| LIME mỗi alert p50 / p95, chỉ lời gọi giải thích | 9,9 / 13,0 ms |
| Sai số cộng TreeSHAP lớn nhất | 8,53 × 10⁻¹⁴ |

Đủ 136 khối liên tiếp; đã resume từ 186.368 dòng. Tổng thời gian xử lý
trong các khối **311 giây** (5 phút 11 giây), không tính khoảng gián đoạn,
kiểm hash đầu vào hay nạp bundle. Trước đó đo 3 đoạn cố định, 569 alert:
2 luồng mất 6,63 giây sau khởi động, LIME chiếm 89%; dự toán 301 giây
cho toàn bộ. Đây là số đo CPU, không thử GPU và không phải SLA.

**136 test đạt.** [Số liệu tổng hợp](results/e5-cicids-full.json). Nhãn
ở bảng tổng hợp là nhãn **dự đoán** của TabNet, không phải phân bố nhãn
thật. R² đo độ khớp surrogate trong lân cận LIME, không xác nhận quan hệ
nhân quả. Đây là receipt E5 đầy đủ tại thời điểm chạy seed 42. Census nay
đã được mở rộng lên năm seed trong [báo cáo mới](e5-cicids-full-multiseed.md).
Các lượt vẫn dùng cùng một split theo dòng; không chốt E6, không đo khả năng
chuyển capture, và không phải nghiệm thu toàn bộ đề án.
