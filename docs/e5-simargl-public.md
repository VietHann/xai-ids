# E5 · TreeSHAP toàn bộ cảnh báo SIMARGL public-LABEL

**Đã chạy đủ 5 seed (42–46) ngày 14/12/2026.** Mỗi seed huấn luyện lại LightGBM Stage 1, chọn ngưỡng chỉ trên validation, so receipt với E1 đã lưu, rồi tính TreeSHAP cho mọi vector test được gate đưa vào Attack. Dữ liệu là archive public SIMARGL2021 v1 `LABEL`, cùng split E1; đây không phải sensor `ALERT` hoặc test độc lập mới. E5 này chỉ bao phủ XAI Stage 1 theo phạm vi SIMARGL đã chốt.

## Kết quả

Mỗi seed có 379.274 vector test. Trong đó trung bình 38.190,6 vector qua gate và cả **38.190,6/38.190,6** đều có giải thích (không có alert thiếu giải thích). Coverage theo lớp thật: Normal có trung bình 2.995,8 báo giả được giải thích trên 344.078 dòng; DoS có 34.897/34.897; Port Scanning có trung bình 297,8/299. Gate bỏ sót trung bình 1,2 vector Port Scanning. XAI không tạo giải thích cho mẫu gate đã bỏ sót.

| Chỉ số trên test | Trung bình ± SD qua 5 seed |
|---|---:|
| FPR | 0,8707% ± 0,0226 điểm % |
| FNR | 0,00341% ± 0,00238 điểm % |
| F1 nhị phân | 0,95916 ± 0,00102 |
| ROC-AUC | 0,999964 ± 0,000002 |
| Average precision | 0,999593 ± 0,000036 |
| TreeSHAP cho mỗi alert | 0,469 ± 0,078 ms |

TreeSHAP dùng `tree_path_dependent` với cover của model train, giải thích **raw margin nhị phân Attack**. Additivity được kiểm cho mỗi alert; sai lệch tuyệt đối lớn nhất trên năm seed là `6,31e-14`. Thời gian chỉ tính phần tạo TreeSHAP theo batch trong tiến trình local, không gồm train, threshold, load model, I/O hoặc phục vụ đồng thời; không phải SLA.

Global mean absolute SHAP được tổng hợp theo **lớp thật trong nhóm đã qua gate**, riêng từng seed rồi lấy trung bình. Năm đặc trưng đầu thường gặp ở DoS là `TCP_WIN_MIN_IN`, `TCP_WIN_MAX_IN`, `TCP_WIN_MIN_OUT`, `TCP_WIN_MAX_OUT`, `FLOW_DURATION_MILLISECONDS`; ở Port Scanning là `TCP_WIN_MIN_IN`, `TCP_WIN_MAX_IN`, `TCP_WIN_MSS_IN`, `TCP_WIN_MAX_OUT`, `TCP_WIN_MIN_OUT`. Đây là liên hệ trong model, không phải quan hệ nhân quả. Nhóm Normal chỉ gồm báo giả, nên ranking của nó mô tả false positives đã được gate, không đại diện toàn bộ Normal.

Bảng đầy đủ theo đặc trưng, lớp, mean/SD, chỉ số theo seed và support được lưu trong [summary JSON](results/e5-simargl-public.json). Mã chạy là [Framework/e5_simargl_public.py](../Framework/e5_simargl_public.py); manifest khóa versions, hash input, E1 receipt và hash mã ở thư mục local `.local/runs/e5-simargl-public-labele/manifest.json`. Row-level JSONL gzip và HTML ví dụ để ngoài Git; có thể tái sinh bằng lệnh:

```sh
XAI_DATA_DIR=/path/to/audited-data XAI_IMAGE=xai-ids:benchmark scripts/local.sh run \
  python Framework/e5_simargl_public.py \
  --data-dir /work/simargl2021-public-e1-prepared \
  --e1-results /work/e1-simargl2021-public-v1 \
  --out /work/e5-simargl-public-labele \
  --seeds 42 43 44 45 46 --max-fpr 0.01 --max-epochs 30 --patience 5
```

Kết quả là phép census giải thích trên các alert thuộc cùng split đã dùng để báo E1, nên không được xem là xác nhận độc lập. Trước split, curation đã xem nhãn toàn archive và loại 6.185.346 dòng thuộc nhóm hash mâu thuẫn; mỗi vector nhất quán còn lại chỉ có trọng số một lần, không theo tần suất dòng. Các giới hạn và support đầy đủ ở [báo cáo E1](simargl-public-e1-full.md) và [audit curation](results/e1-simargl2021-public/conflict-curation-audit.json). SIMARGL2022 sensor được báo tách riêng; không chuyển các kết quả này sang schema `ALERT`.

Đây chưa hoàn tất E5 toàn dự án. Receipt SIMARGL hiện chỉ census TreeSHAP Stage 1 cho 5 seed; LIME Stage 1 trên toàn bộ routed alerts chưa có. E6 Stage 1 LIME đã chạy 90 anchor (30 mỗi lớp), không thay cho E5 full census. NSL và CICIDS có TreeSHAP Stage 1 cùng masks/LIME Stage 2 trong census năm seed, nhưng Stage 1 LIME full-alert và một bundle kết hợp mọi phương pháp cho từng alert vẫn chưa có ([NSL](e5-nsl-full-multiseed.md), [CICIDS](e5-cicids-full-multiseed.md)). Không diễn giải TreeSHAP là giải thích nhân quả.
