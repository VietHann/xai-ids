# E5 · LIME Stage 1 trên toàn bộ alert, 5 seed

**Trạng thái: hoàn tất 15/15 lượt dataset × seed; SIMARGL đã được thay bằng kết quả grouped-vector ngày 18/12/2026.** LIME Stage 1 giải thích xác suất `P(Attack)` của LightGBM cho mọi dòng được gate dự đoán là Attack; TreeSHAP Stage 1 được giữ trong cùng JSONL. Năm seed là 42–46. Mỗi seed dùng 512 dòng train thật làm background và 500 perturbation cho mỗi lời giải thích LIME. Kết quả SIMARGL cũ bên dưới không còn là kết quả chính.

## Kết quả

| Nguồn | Test rows/seed | Alert được giải thích/seed, mean ± SD | Tổng alert qua 5 seed | LIME R² mean/alert, mean ± SD theo seed | LIME R² p50, mean ± SD theo seed | LIME ms/alert, mean ± SD theo seed | Max TreeSHAP additivity error |
|---|---:|---:|---:|---:|---:|---:|---:|
| NSL-KDD | 22.544 | 11.392 ± 0 | 56.960 | 0,2590 ± 0,0405 | 0,2755 ± 0,0770 | 56,06 ± 0,93 | 4,17e-14 |
| CICIDS-2017 | 277.776 | 25.804,6 ± 49,3 | 129.023 | 0,1188 ± 0,0251 | 0,1229 ± 0,0261 | 27,41 ± 2,21 | 9,59e-14 |
| SIMARGL2021 public v1 (`LABEL`), grouped-vector | 380.959 | 39.241,4 ± 59,6 | 196.207 | 0,1854 ± 0,0942 | 0,2127 ± 0,1275 | 20,17 ± 0,73 | 1,21e-13 |
| **Tổng** | — | — | **382.190** | — | — | — | — |

![LIME R² trung bình và latency trung bình từng seed trên ba nguồn; dấu kim cương và thanh lỗi biểu diễn mean ± SD qua seed.](results/e5-stage1-lime/lime-r2-latency.png)

[Tải biểu đồ SVG](results/e5-stage1-lime/lime-r2-latency.svg). Mỗi chấm là một seed; mean ± SD là độ phân tán giữa năm lần chạy.

R² và latency được lấy từ từng alert, tóm tắt trong từng seed, rồi tính mean ± sample SD qua năm seed. Vì vậy độ lệch giữa seed phản ánh cả thay đổi seed/model và mẫu alert. Kết quả LIME có tính biến thiên đáng kể; R² thấp trên CICIDS và SIMARGL cho thấy không nên xem một lời giải thích tuyến tính cục bộ là surrogate tốt cho mọi alert. Additivity rất nhỏ của TreeSHAP chỉ xác nhận tính nhất quán số học của phép cộng attribution, không đo fidelity của LIME.

Các lượt chạy đối chiếu lại ngưỡng, metric và receipt E1 trước khi tạo giải thích. Threshold được chọn trên validation theo mục tiêu max-FPR 1%; FPR test vẫn có thể lệch khỏi 1%. Alert là dự đoán qua gate, gồm cả false positive. Mẫu gate bỏ sót không có giải thích, và số hàng được nêu là split test E1 hiện hành, không phải capture độc lập mới. Job chạy trong Colab T4 để không tải compute lên máy local; manifest ghi phiên bản thư viện và giới hạn 2 thread. LightGBM/LIME trong cấu hình này chạy CPU, nên không xem các con số latency là benchmark tăng tốc GPU.

## Nguồn SIMARGL và giới hạn

Mẫu số SIMARGL chính dùng archive public SIMARGL2021 v1 với cột nhãn `LABEL`, theo quyết định phạm vi đã chốt. Kết quả chính ở hàng trên dùng grouped-vector split: 2.773 nhóm vector có label conflict được giữ nguyên trong partition và mọi hash feature trùng nằm cùng split; không dùng nhãn toàn archive để loại chúng trước split. Đây là random vector split, không phải capture holdout độc lập. Kết quả SIMARGL cũ với archive-wide conflict curation được giữ trong [báo cáo lịch sử](e5-simargl-public.md). Không trộn SIMARGL2022 v1 `ALERT`; nguồn đó được báo riêng trong [E1 capture-day](simargl2022-e1-capture-day.md).

Các số đo latency chỉ tính phần giải thích trong tiến trình Colab T4, không bao gồm toàn bộ inference/service path và không phải SLA. Chưa có đánh giá analyst SOC, perturbation được xác nhận giữ ràng buộc flow, hoặc xác nhận chất lượng trên lưu lượng production. E5 Stage 1 LIME census hoàn tất; các mục giới hạn nghiên cứu và các phần E6 còn mở vẫn được ghi trong [báo cáo tổng hợp](final-research-report.md) và [audit hoàn tất](completion-audit.md).

## Receipt và tái lập

| Bộ dữ liệu | Aggregate summary | Manifest | Receipt 5 seed |
|---|---|---|---|
| NSL-KDD | [JSON](results/e5-stage1-lime/nsl-kdd/summary.json) | [manifest](results/e5-stage1-lime/nsl-kdd/manifest.json) | [seed receipts](results/e5-stage1-lime/nsl-kdd/seed-receipts.json) |
| CICIDS-2017 | [JSON](results/e5-stage1-lime/cicids-2017/summary.json) | [manifest](results/e5-stage1-lime/cicids-2017/manifest.json) | [seed receipts](results/e5-stage1-lime/cicids-2017/seed-receipts.json) |
| SIMARGL2021 public v1, grouped-vector | [JSON](results/e5-stage1-lime/simargl2021-grouped-vector/summary.json) | [manifest](results/e5-stage1-lime/simargl2021-grouped-vector/manifest.json) | [seed receipts](results/e5-stage1-lime/simargl2021-grouped-vector/seed-receipts.json) |

Các bảng CSV được xuất trực tiếp từ receipt đã xác thực: [tổng hợp](results/e5-stage1-lime/e5-stage1-lime-summary.csv), [15 lượt theo seed](results/e5-stage1-lime/e5-stage1-lime-per-seed.csv), [R² theo lớp thật, mean ± SD qua năm seed](results/e5-stage1-lime/e5-stage1-lime-by-class.csv), và [chi tiết R² từng lớp theo seed](results/e5-stage1-lime/e5-stage1-lime-by-class-per-seed.csv). Ngày 21/12, regression audit phát hiện và sửa các CSV SIMARGL tổng quát còn trỏ tới split E1 đã supersede; [biên bản tái sinh bảng và hash](results/e5-stage1-lime-summary-rebuild-20261221.md). CSV per-seed giữ ngưỡng validation, metric test, count alert, latency, additivity và SHA-256 từng output.

Mỗi receipt giữ số alert, coverage/metric, R²/latency LIME và SHA-256 của gzip cùng manifest. File JSONL gzip từng alert không đưa vào Git; chúng được lưu tại `.local/runs/e5-colab-results/<dataset>/seed42..seed46/`, tổng dung lượng khoảng 130 MB. Số dòng gzip, SHA-256 từng file, SHA manifest, và tổng alert đã được xác minh trước khi ghi bảng này. Có thể chạy lại bằng runner resume trong [Framework/e5_stage1_multiseed.py](../Framework/e5_stage1_multiseed.py) và [Framework/e5_simargl_public.py](../Framework/e5_simargl_public.py), với input bundle, E1 receipts và cấu hình đúng manifest tương ứng.

Tái sinh biểu đồ từ receipt đã lưu (Docker image benchmark có Matplotlib):

```sh
repo="$(pwd -P)"
docker run --rm --network none --cpus 2 --memory 2g \
  --user "$(id -u):$(id -g)" -e MPLCONFIGDIR=/tmp/mpl \
  --mount "type=bind,source=$repo,target=/workspace,readonly" \
  --mount "type=bind,source=$repo/docs/results/e5-stage1-lime,target=/out" \
  --workdir /workspace xai-ids:benchmark \
  python scripts/plot_e5_stage1_lime.py \
  --results-dir /workspace/docs/results --output-dir /out
```
