# E1 đầy đủ trên archive public SIMARGL2021 v1

> **Lưu trữ lịch sử, không còn là kết quả E1 chính.** Rà soát phát hiện
> curation đã dùng nhãn toàn archive để loại 2.773 nhóm vector mâu thuẫn trước
> khi chia tập. Kết quả này được giữ để truy vết; 35 lượt SIMARGL trong mẫu số
> chính 105/105 hiện dùng [grouped-vector split đã xác minh](simargl-public-grouped-vector.md),
> giữ các cặp nhãn xung đột cùng partition và không có hash vector giao giữa
> train/validation/test.

**35/35 lượt hoàn tất ngày 14/12/2026**: bảy mô hình × năm seed (42–46), chạy CPU trên toàn bộ split vector đã chuẩn bị, không đặt thêm row cap. Phạm vi này dùng archive H2020 SIMARGL2021 v1 public với schema `LABEL`, theo quyết định của người dùng; đây không phải schema sensor `ALERT` trong loader bàn giao và SIMARGL2022 được báo riêng.

## Nguồn và chuẩn bị dữ liệu

- Archive: `h2020simargl/simargl2021-network-intrusion-detection-dataset`; SHA-256 `489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40`.
- Đọc đủ bốn CSV theo chunk 250.000 dòng; đối chiếu `source-audit.json` với audit toàn archive **40.263.811 dòng**. Mapping tám giá trị `LABEL` thành Normal, Denial of Service và Port Scanning.
- Hợp nhất các cặp vector/nhãn: **1.269.840**. Curation trước khi split xác định **2.773 hash vector có nhãn không nhất quán**, rồi loại cả nhóm. Những nhóm đó chiếm **6.185.346/40.263.811 dòng nguồn (15,36%)**: Normal 2.254.479, DoS 721.368, Port Scanning 3.209.499 dòng bị loại. Còn **1.264.245 vector duy nhất, nhất quán**: Normal 1.146.925, DoS 116.324, Port Scanning 996. Bảng [audit curation](results/e1-simargl2021-public/conflict-curation-audit.json) ghi cả hash cache và mẫu số.
- Split ngẫu nhiên phân tầng theo vector duy nhất, seed 42, 60/10/30: train **758.546**, validation **126.425**, test **379.274**. Support test: Normal 344.078, DoS **34.897**, Port Scanning **299**. Exact feature hash không giao giữa split sau curation; tuy vậy nhãn từ toàn archive đã được dùng để loại conflict groups trước chia.
- Metric E1 là **unweighted trên các vector duy nhất còn lại**: mỗi vector đóng góp một quan sát, không nhân theo số lần xuất hiện trong archive. Các vector được giữ đại diện cho 34.078.465 dòng nguồn, nhưng số liệu không phải ước lượng theo phân bố row-frequency của đủ 40.263.811 dòng.
- Chỉ 12 trường dự đoán được dùng; bỏ cột nhận dạng, địa chỉ, port, thời gian/ID. MaxAbsScaler và one-hot `PROTOCOL_MAP` chỉ fit train. Stage 1 không oversample. Chi tiết và hash trong [audit chuẩn bị](results/e1-simargl2021-public/source-audit.json).

## Giao thức và kết quả

Chọn ngưỡng riêng cho mỗi model/seed trên validation để đạt FPR quan sát không quá 1%; khóa ngưỡng rồi chấm test. Kết quả dưới là trung bình ± SD của năm seed; tỷ lệ FPR/FNR biểu diễn theo phần trăm. Toàn bảng có metric ở [summary.csv](results/e1-simargl2021-public/summary.csv), số liệu/threshold từng seed ở [runs.csv](results/e1-simargl2021-public/runs.csv), chỉ số theo lớp ở [classes.csv](results/e1-simargl2021-public/classes.csv), hash nguồn/split/mã ở [manifest](results/e1-simargl2021-public/manifest.json), audit chuẩn bị và curation ở [source-audit](results/e1-simargl2021-public/source-audit.json) / [conflict audit](results/e1-simargl2021-public/conflict-curation-audit.json), và image CPU cùng giới hạn chạy ở [runtime](results/e1-simargl2021-public/runtime.json).

| Mô hình | Validation FPR | Test FPR | Test FNR | Test F1 | Test ROC-AUC |
|---|---:|---:|---:|---:|---:|
| LightGBM | 0,8820 ± 0,0215 | **0,8707 ± 0,0226** | **0,0034 ± 0,0024** | 0,9592 ± 0,0010 | 0,999964 |
| Random Forest | 0,9967 ± 0,0026 | 0,9665 ± 0,0072 | 0,0210 ± 0,0032 | 0,9548 ± 0,0003 | 0,999912 |
| AdaBoost | 0,9971 ± 0,0012 | 0,9775 ± 0,0057 | 0,0864 ± 0,0169 | 0,9540 ± 0,0002 | 0,999928 |
| MLP | 0,9992 ± 0,0000 | 0,9745 ± 0,0283 | 0,5285 ± 0,2851 | 0,9519 ± 0,0018 | 0,999462 |
| DNN | 0,9992 ± 0,0000 | 0,9575 ± 0,0159 | 4,2221 ± 3,8349 | 0,9335 ± 0,0193 | 0,998343 |
| KNN | 0,2119 ± 0,0000 | 0,1907 ± 0,0000 | 0,1534 ± 0,0000 | **0,9900 ± 0,0000** | 0,998981 |
| Linear SVM | 0,9992 ± 0,0000 | **1,0082 ± 0,0000** | 66,3570 ± 0,0000 | 0,4689 ± 0,0000 | 0,952067 |

FPR/FNR là metric cho gộp lớp Normal/Attack trên test. Không nên đọc riêng F1 hay AUC để chọn IDS: KNN có F1 tổng cao nhất nhưng test Port Scanning bỏ sót **33/299 (11,04%)**; LightGBM bỏ sót **1,2/299 trung bình (~0–2 mỗi seed; 0,40%)**; RF bỏ sót 7,4/299 (2,47%); AdaBoost 13/299 (4,35%); MLP 156,4/299 (52,31%); DNN 202,8/299 (67,83%); SVM bỏ sót toàn bộ 299. Support và SD theo lớp ở CSV; số FN phân số là trung bình qua seed.

Nếu chọn model cho bước tiếp theo theo quy tắc “minimize validation FNR among models with validation FPR ≤1%”, LightGBM đứng đầu: FPR trung bình 0,8820%, FNR tổng 0 và FN Port Scanning 0/100. Quy tắc được chốt khi đọc ma trận validation, không được đăng ký trước; test trong bảng là kết quả đã chấm sau khi khóa model/ngưỡng và không dùng để chọn lại. FPR/FNR test và lớp hiếm là phép xác nhận có điều kiện trên split vector này, không chứng minh tổng quát hóa sang capture mới. Ngưỡng validation được chọn riêng cho từng model, nên không so độ nhạy bằng FPR test đơn lẻ.

## Giới hạn và cách dùng kết quả

1. Split ngẫu nhiên không giữ riêng capture/ngày. Conflict curation nhìn nhãn của cả archive trước khi chia, nên test là có điều kiện trên bước lọc chất lượng nhãn; đây không phải một raw-row untouched holdout. Exact feature hash của vector còn lại không giao giữa split, nhưng các phiên/capture và biến thể dòng khác nhau có thể giao.
2. Hơn 6,18 triệu dòng nguồn bị loại theo conflict groups; các dòng còn lại không được frequency-weight khi huấn luyện/đánh giá. Vì thế estimand là hiệu năng trên **unique, nonconflicting feature vectors**, không phải hiệu năng tính theo dòng nguồn hoặc lưu lượng.
3. Port Scanning chỉ có **996 vector nhất quán** trước split, **299 test**. Ước lượng theo lớp này còn nhạy với ít sai sót; không gộp DoS lớn lấn át nó.
4. Baseline strict theo part/ngày trước đó chỉ có **39 vector Attack mới** trong test, toàn Port Scanning và không có DoS ở validation/test. Nó không đo được chuyển ngày của DoS hoặc nghiệm thu đủ lớp.
5. Do khác schema và thời gian nguồn, không gắn kết quả này nhãn `ALERT` hay gọi là tái lập nguyên xi dữ liệu sensor bàn giao. SIMARGL2022 v1 đã xác minh vẫn là kết quả riêng, không thay đổi mẫu số hoặc được gộp ở đây.

Vì vậy có thể ghi **E1 105/105 lượt hoàn tất về ma trận tính toán theo các nguồn đã chốt** (35 NSL, 35 CICIDS2017, 35 SIMARGL2021 public-LABEL). Điều này không đồng nghĩa đã nghiệm thu khả năng chuyển capture của SIMARGL hoặc toàn bộ đề án. P0, P5/E5, P6/E6 và kiểm chứng sensor mới vẫn theo checklist.

Tái lập chuẩn bị và ma trận bằng Docker local (cần archive public khớp SHA-256 đã nêu và audit JSON đã lưu trong `docs/results/simargl-public-archive.json`):

```sh
XAI_DATA_DIR=/path/to/audited-data XAI_IMAGE=xai-ids:benchmark scripts/local.sh run \
  python RoEduNet-SIMARGL2021/public_e1_prepare.py \
  --archive /data/simargl2021-v1/simargl2021-v1.zip \
  --audit /workspace/docs/results/simargl-public-archive.json \
  --cache /work/simargl2021-public-e1-cache \
  --out /work/simargl2021-public-e1-prepared --seed 42 --chunk-rows 250000

XAI_DATA_DIR=/path/to/audited-data XAI_IMAGE=xai-ids:benchmark scripts/local.sh run \
  python Framework/e1_matrix.py \
  --simargl2021 /work/simargl2021-public-e1-prepared \
  --out /work/e1-simargl2021-public-v1 \
  --max-epochs 30 --patience 5 --seeds 42 43 44 45 46 \
  --models lgbm rf ada knn mlp dnn svm
```

Run manifest khóa hash nguồn, artifact, mã và tùy chọn. Các JSON/log từng seed cùng cache dữ liệu lưu ngoài Git trong `.local/runs/e1-simargl2021-public-v1`; repo giữ manifest và bảng metric gộp theo seed, không có dữ liệu theo dòng.
