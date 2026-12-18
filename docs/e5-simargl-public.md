# E5 · TreeSHAP toàn bộ cảnh báo SIMARGL public-LABEL

> **Kết quả lịch sử trên split E1 đã thay thế.** Census dưới đây khớp split
> SIMARGL E1 cũ có archive-wide label curation; không dùng làm E5 chính sau khi
> E1 chuyển sang [grouped-vector protocol](simargl-public-grouped-vector.md).
> Census grouped-vector hiện hành đã hoàn tất và được công bố riêng tại
> [báo cáo E5 grouped-vector](e5-simargl-public-grouped-vector.md) cùng
> [receipts](results/e5-stage1-lime/simargl2021-grouped-vector/).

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

Các số TreeSHAP và LIME trang này đều là kết quả lịch sử trên split đã curation. Chúng được thay bằng grouped-vector E5: **196.207/196.207 alert instances**, LIME R² mean 0,1854 ± 0,0942 và latency 20,17 ± 0,73 ms/alert. Xem [báo cáo grouped-vector](e5-simargl-public-grouped-vector.md) và [receipt](results/e5-stage1-lime/simargl2021-grouped-vector/). E6 Stage 1 LIME 90 anchor (30 mỗi lớp) vẫn là một thí nghiệm khác. NSL/CICIDS Stage 1 LIME cũng đã hoàn tất; các kết quả ba nguồn được báo riêng theo split và manifest. Attribution mô tả hành vi của model, không phải giải thích nhân quả. Dù census LIME đã đủ coverage alert qua gate, chưa có perturbation flow-valid hay đánh giá analyst SOC.
