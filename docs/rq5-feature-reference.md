# RQ5 · Đối chiếu top đặc trưng với XAI-IDS (2024)

Đã trích trực tiếp Tables 10–12 ở trang in 21 của [PDF gốc](handoff-original/XAI-IDS.pdf)
và đối chiếu top-5 theo lớp với global XAI đã lưu trong repo. Script
[`Framework/compare_rq5_reference.py`](../Framework/compare_rq5_reference.py)
khóa SHA-256 của PDF và ba JSON đầu vào, chuẩn hóa viết hoa/dấu câu và ghi
riêng các alias đã dùng. Có thể tái tạo CSV/JSON bằng:

```sh
python3 Framework/compare_rq5_reference.py \
  --out docs/results/rq5-table10-12-feature-overlap.json
```

## Kết quả overlap tên đặc trưng

`n/5` là số tên đặc trưng trùng giữa hai danh sách top-5 sau chuẩn hóa; không
phải chỉ số chất lượng hay thống kê suy luận.
Support ở bảng local là support seed 42; riêng thứ hạng SIMARGL lấy trung bình
ranking năm seed 42–46.

| Dataset / bảng | Lớp | Trùng | Support local | Nguồn ranking hiện tại |
|---|---|---:|---:|---|
| SIMARGL public-LABEL / 10 | Normal | 3/5 | 2.963 | TreeSHAP Stage 1, false positives qua gate |
|  | DoS | 3/5 | 34.897 | TreeSHAP Stage 1, 5 seed |
|  | Port Scanning | 3/5 | 297 | TreeSHAP Stage 1, 5 seed |
| CICIDS-2017 / 11 | BENIGN | 4/5 | 254.587 | TreeSHAP Stage 1, seed 42 |
|  | DoS/DDoS | 1/5 | 22.018 | TabNet masks, seed 42 |
|  | PortScan | 1/5 | 671 | TabNet masks, seed 42 |
|  | Bot | 3/5 | 235 | TabNet masks, seed 42 |
|  | Web Attack | 2/5 | 40 | TabNet masks, seed 42 |
|  | Brute Force | 1/5 | 212 | TabNet masks, seed 42 |
|  | Infiltration | 2/5 | 11 | TabNet masks, seed 42 |
| NSL-KDD / 12 | Normal | 3/5 | 9.711 | TreeSHAP Stage 1, seed 42 |
|  | DoS | 0/5 | 7.008 | TabNet masks, seed 42 |
|  | Probe | 1/5 | 2.396 | TabNet masks, seed 42 |
|  | R2L | 0/5 | 1.120 | TabNet masks, seed 42 |
|  | U2R | 0/5 | 48 | TabNet masks, seed 42 |

SIMARGL local ranking không đưa `TCP_WIN_SCALE_IN` vào top-5 ở lớp nào, dù
bài báo ghi đây là đặc trưng đứng đầu chung ở Table 10. CICIDS overlap cao nhất
ở BENIGN và Bot; NSL overlap thấp ở các lớp tấn công, đặc biệt 0/5 ở DoS, R2L
và U2R. U2R chỉ có 48 dòng đúng lớp qua gate trong global XAI seed 42. Các
khác biệt này là quan sát để thảo luận, không dùng để chọn/tuning mô hình.

## Giới hạn so sánh

- Captions Tables 10–12 không chỉ rõ một classifier hoặc quy tắc gộp ranking
  duy nhất. Phần văn bản xung quanh mô tả SHAP toàn cục trên nhiều AI model;
  vì vậy không thể tái lập chính xác các bảng chỉ từ top-5 trong PDF.
- Artifact local trộn hai mục tiêu khác nhau: Stage 1 LightGBM giải thích
  nhị phân Attack/Normal; Stage 2 TabNet masks giải thích phân lớp Attack.
  Bài báo trình bày IDS phân lớp đa lớp. Ranking Normal local do Stage 1 tạo,
  không phải giải thích Normal từ cùng một bộ phân loại đa lớp.
- SIMARGL Normal local là **2.963 false positives được gate ở seed 42**, không phải
  toàn bộ 344.078 Normal; SIMARGL dùng public v1 `LABEL` và curation đã xét
  nhãn toàn archive trước split. Bài báo dùng RoEduNet-SIMARGL2021; nguồn/schema
  và cách curation không được coi là đồng nhất.
- CICIDS/NSL local dùng một Core bundle seed 42 và Stage 2 chỉ trên dòng qua
  gate; SIMARGL Stage 1 dùng 5 seed. Support do đó không tương ứng mẫu số của
  bài báo. Không diễn giải overlap thành fidelity, agreement giữa explainer,
  hoặc bằng chứng rằng đặc trưng gây ra tấn công.
- So sánh giữ nguyên lỗi in `Packed Length Std` của Table 11 và ghi alias
  tường minh sang `Packet Length Std`; các alias còn lại đổi dạng viết tắt
  `FLOW_DURATION_MS` và `Init_Win_Bytes_Fwd/Bwd` về tên trường hiện tại.

CSV theo lớp và JSON có đầy đủ hai danh sách top-5, support, method, seed,
overlap, alias và input hashes ở
[`docs/results/rq5-table10-12-feature-overlap.csv`](results/rq5-table10-12-feature-overlap.csv)
và [JSON](results/rq5-table10-12-feature-overlap.json). Kết luận RQ5 vẫn một
phần: đây là đối chiếu tên đặc trưng mô tả, chưa phải tái lập phương pháp hoặc
đánh giá chuyên gia.
