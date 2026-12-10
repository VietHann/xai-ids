# Bàn giao XAI-IDS cho người tiếp quản

> **Cập nhật sau bàn giao:** Astra đã hoàn tất chấm **10/10 ngày, 63.195.145 dòng** CICIDS2018. FPR **0,0345%** (20.564/59.659.723), FNR **97,0894%** (3.432.520/3.535.422). [Kết quả và bằng chứng đủ 10 ngày](cicids-improved-transfer-full.md). Không còn ngày nào chờ chấm theo giao thức này. Mục 3 bên dưới giữ lại số liệu lịch sử lúc chuyển giao.

**Chốt lúc 00:50 ngày 11/12/2026 (giờ Việt Nam).** Đây là điểm bắt đầu cho
agent tiếp theo, không phải xác nhận nghiệm thu. Repo `VietHann/xai-ids`;
tiếp tục trên **`e2-matched-budget`**. Mã và bằng chứng trước file bàn giao
ở commit [`b06994b`](https://github.com/VietHann/xai-ids/commit/b06994b0f842c01b84e6527c46e807d39353c933);
`main` vẫn ở `1fdba48f7c976d9aa14cf6eeefcb07fc534528a1` (P3).
Không có thao tác merge/xóa nhánh. Nhánh hiện tại đã chứa tất cả thay đổi
cần bàn giao ở đây; không gộp các nhánh cũ chỉ vì chúng còn tồn tại.

## 1. Phạm vi và tài liệu cần đọc

- **Đề tài:** giải thích cảnh báo phát hiện xâm nhập mạng. Tầng 1 LightGBM
  phân Normal/Attack với ngưỡng chọn trên validation theo giới hạn tỷ lệ báo
  giả (FPR). Tầng 2 TabNet + k-Means SMOTE phân loại dạng Alert, học trên hàng
  Attack thật; đánh giá cần tách oracle tầng 2 và toàn hệ thống hai tầng.
  XAI gồm TreeSHAP, LIME và TabNet Masks. Ba bộ yêu cầu: NSL-KDD,
  CICIDS2017, RoEduNet-SIMARGL2021.
- Đọc [checklist nghiệm thu](acceptance-checklist.md), [ma trận đề án](experiment-plan.md),
  [trạng thái dự án](project-status.md), và
  [tài liệu bàn giao gốc trên Drive](https://drive.google.com/drive/folders/1bTspNqiLci3KY_Z7Oadvy24GxE_OU78N?usp=sharing).
  Có 5 tài liệu bàn giao được rà soát; bảng tiến độ và số liệu cũ không thay
  cho log từng seed. Drive không có bộ dataset/artifact được xác nhận.
- **Chạy phòng thủ offline** trên bộ chuẩn; chưa có bằng chứng cho traffic
  live hoặc gói production. Không đẩy raw data, file trung gian có bản ghi,
  model checkpoint hoặc tài liệu riêng lên GitHub.

## 2. Đã làm gì và mức bằng chứng

| Pha | Đã kiểm | Việc chưa chốt |
|---|---|---|
| P0–P3 | P0 được báo đã xong từ bàn giao; P1–P3 đã gộp trên nền repo, gồm runner hai tầng, resampling và phân tích lỗi. | P0 không có log gốc từng seed để tái lập đầy đủ. Không biến kết quả E1 thành số P0. |
| E1 | [105 lượt pilot có giới hạn dòng](e1-stage1-pilot.md); [35/35 lượt đầy đủ NSL](e1-nsl-full.md); [CICIDS giữ ngày](cicids-day-baselines.md); [một baseline SIMARGL public theo thời gian](simargl-forward-stage1.md). | Chưa chạy đủ 35 lượt trên split CICIDS2017 không cắt dòng. SIMARGL sensor bàn giao chưa xác minh được. |
| E2 | [40 lượt NSL/CICIDS attack-only](e2-matched-results.md). Macro-F1 LightGBM tương ứng 0,700/0,981, TabNet + k-Means SMOTE 0,588/0,668; NSL U2R có tín hiệu recall riêng, không chọn cấu hình chỉ từ trung bình. | CICIDS E2 chia theo dòng, không phải giữ capture. Báo fallback và các giá trị one-hot phân số. [Guard E1/E2](e1-e2-run-identity.md) đã chặn nhầm dataset/seed/checkpoint, không thay kết quả lịch sử; E3–E6 chưa áp hợp đồng kiểm receipt E2 mới. |
| E3 | [So sánh theo ngân sách](e3-matched-results.md) và [replay mặc định vs theo ngân sách](e3-native-vs-matched.md): 160 dòng, gồm 80 dòng cũ tái lập; không train lại. | Trên CICIDS chia dòng, hai tầng + LightGBM có macro-F1 0,9095 ở mặc định vs 0,8929 của LightGBM một tầng, nhưng thua khi đối sánh theo ngân sách (0,6000 vs 0,6447). Hai tầng + TabNet thấp hơn LightGBM một tầng ở cả hai. Không suy ra chuyển nguồn. |
| E4 / Core | [Cờ xem lại tùy chọn](core-review-policy.md) đã kiểm từ train đến JSON/HTML trên NSL và CICIDS. Chọn trên validation theo tải review; bật/tắt trên cùng model giữ nguyên ID, điểm, nhãn và số Alert; bundle cũ vẫn chạy. [Core NSL](core-nsl-reproduce.md), [Core CICIDS](core-cicids-reproduce.md) chạy được từ CSV đặc trưng trên CPU. | Hiệu quả ưu tiên review trên capture mới chưa xác nhận, raw SIMARGL và live traffic chưa tích hợp. Không bật mặc định nếu chưa có căn cứ vận hành. |
| E5 | [11.392 Alert NSL](e5-nsl-full.md) và [25.827 Alert CICIDS](e5-cicids-full.md) ở seed 42 đã có TreeSHAP, Masks và LIME; JSON/HTML có thể demo. [KernelSHAP tầng 2](nsl-stage2-kernelshap.md) mới là phép thử mẫu NSL. | Chưa đủ toàn ma trận, SHAP toàn cục theo lớp và xác nhận phạm vi SIMARGL. Số giải thích đủ không chứng minh mô hình phát hiện tốt hoặc giải thích đúng. |
| E6 | [5 seed mô hình × 3 seed LIME trên 72 Alert NSL/CICIDS](e6-real-neighbors.md). MAE xác suất LIME chuẩn vs dự đoán hằng tại Alert: NSL **0,407 vs 0,308**; CICIDS **0,453 vs 0,139**. Đã kiểm support, trùng mẫu và độ nhạy; kết quả không đồng nghĩa mọi Alert/giải thích đều kém. | Chưa có phép kiểm tương đương cho SIMARGL hoặc toàn bộ các tầng. Không diễn giải attribution là nguyên nhân. Để tái lập đúng digest của phép E6 này, dùng commit [`da49c13`](https://github.com/VietHann/xai-ids/tree/da49c13cd230eae747f2b463d8d7734b3d4eeb83). |
| P7 | Phần mở rộng 15 nhãn CICIDS/UNSW-NB15 được coi là tùy chọn. | Không làm trước các việc nghiệm thu chính. |

Ba kết quả âm tính cần giữ khi báo cáo: (1) NSL LightGBM seed 42 có FPR
0,995% trên validation nhưng **8,44%** trên test chuẩn (FNR **17,62%**);
(2) trên CICIDS giữ ngày, FPR dưới 1% không ngăn được FNR **77,6%–gần
100%**; (3) kết quả chuyển nguồn bên dưới cũng không đạt về bỏ sót.
**159 test phần mềm đạt** khi ghép E3, E6, Core/E4 và guard E1/E2; không coi
số test phần mềm là điểm nghiên cứu.

## 3. CICIDS2017 improved → CICIDS2018 improved: checkpoint bàn giao

Đây là **thử nghiệm chuyển nguồn bổ sung của tầng 1**, không thay E1 trên bộ
đề tài. [Kiểm dữ liệu](cicids-cross-source-protocol.md) đã đọc 10/10 file,
**63.195.145 dòng**, CRC từng CSV; **chấm mô hình mới 7/10 ngày**.
Mô hình LightGBM seed 42 khóa 7 cột, train Mon–Thu 2017 (1.552.419 dòng),
validation Fri 2017 (547.557 dòng). Ngưỡng đóng băng
`0.8671401323482899`. Validation FP 47/292.611 và FN 159.814/254.946;
không dùng kết quả 2018 để chỉnh cutoff. Chính sách chính: Attempted → Normal;
báo phép kiểm độ nhạy bỏ Attempted và hàng có vector đã thấy ở 2017.

| Ngày đã chấm đủ | Tổng dòng | FP / Normal | FN / Attack | FPR | FNR | CRC-32 |
|---|---:|---:|---:|---:|---:|---|
| 2018-02-14 | 5.898.350 | 1.566/5.804.153 | 405/94.197 | 0,027% | 0,430% | `af553b82` |
| 2018-02-15 | 5.410.102 | 839/5.379.052 | 22.920/31.050 | 0,016% | 73,816% | `8aec59d2` |
| 2018-02-16 | 7.390.266 | 866/5.587.106 | 1.803.022/1.803.160 | 0,015% | 99,992% | `e9afc9aa` |
| 2018-02-20 | 6.054.702 | 2.099/5.764.577 | 290.125/290.125 | 0,036% | 100,000% | `e0a48bbb` |
| 2018-02-21 | 6.962.593 | 1.348/5.878.570 | 1.084.023/1.084.023 | 0,023% | 100,000% | `d485a089` |
| 2018-02-22 | 6.071.153 | 942/6.071.028 | 60/125 | 0,016% | 48,000% | `41f6b62e` |
| 2018-02-23 | 5.976.481 | 3.429/5.976.323 | 98/158 | 0,057% | 62,025% | `04bf895f` |
| **Gộp 7 ngày, chưa phải điểm cả bộ** | **43.763.647** | **11.089/40.460.809** | **3.200.653/3.302.838** | **0,027%** | **96,906%** | |

- Còn **28/02, 01/03, 02/03/2018** chưa chấm. Ngày 28/02 đã lưu **320
  MiB** dữ liệu nén ở môi trường chạy trước; chưa kiểm CRC xong. Lịch tự
  chạy đã tạm dừng để tránh chạy trùng khi chuyển giao. 7 báo cáo ngày cũ
  đã hoàn thành và không đổi. Không có quy trình huấn luyện nền đang chạy.
- [Runner và lệnh tái lập](cicids-improved-transfer-run.md) dùng ZIP improved
  từ [nhóm tác giả](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/),
  kiểm phiên bản, kích thước, SHA-256 bản 2017 và CRC member. Đừng trộn
  CSV CICIDS2017 gốc vào archive improved. Không cần GPU để chấm tầng 1;
  nguồn HTTP gián đoạn, chu kỳ tải là nút thắt đã quan sát.
- Bundle và báo cáo chạy chi tiết **không có trong GitHub**. Nếu có quyền
  truy cập đúng máy chứa artifact, giữ nguyên bundle và các báo cáo từng
  ngày, dùng digest lock
  `1f20501ac94aa6e56b8cb4c77919af6d75719ce2cedf2163878dc803eb5924b0`,
  chấm tiếp từng CSV còn thiếu theo runbook rồi merge cùng digest. Nếu ở
  máy khác không có artifact, tái lập từ archive nguồn theo runbook, ghi
  phiên bản/phần cứng và digest mới; chấm lại theo cùng protocol. **Không
  ghép lẫn các báo cáo khác digest.** Không dùng một JSON chấm dở để ghi
  `coverage=full`; chỉ đánh dấu khi đủ 10 ngày và mẫu khớp manifest.

## 4. Nên tiếp tục theo thứ tự này

1. **Khóa demo trước.** Chạy lại [NSL runbook](demo-nsl-runbook.md) và
   luồng Core CICIDS; giữ ví dụ đầu vào, output, test và danh sách giới hạn.
   Khi demo, cho thấy Alert, thứ tự ưu tiên review và giải thích của từng tầng.
2. **Giữ kết quả đủ 10 ngày 2018 làm bằng chứng chuyển nguồn.** Không cần
   chấm lại ba ngày cũ. Nếu đổi đặc trưng, model hoặc ngưỡng, đó là thử
   nghiệm mới: khóa lựa chọn từ train/validation và kiếm capture ngoài
   chưa dùng để xác nhận.
3. **Chạy E1 CICIDS2017 đủ 7 mô hình × 5 seed, không dùng `--max-*-rows`.**
   Split gốc đã chuẩn bị và đối chiếu digest có **925.918 dòng sau lọc và
   bỏ trùng**: 555.550 train / 92.592 val / 277.776 test; đây là row split,
   không phải 2.099.976 hàng improved hay toàn bộ các hàng nguồn. Dùng
   môi trường đúng dependency theo repo và thư mục output mới. Ví dụ:

   ```bash
   OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
   python Framework/e1_matrix.py --cicids-2017 "$CIC_PREPARED" \
     --out e1-cic-uncapped-v2 --max-epochs 30 --patience 5
   ```

   `CIC_PREPARED` là thư mục đầu vào đã chuẩn bị, không phải một file ZIP;
   lại đối chiếu digest với manifest đã lưu. Kiểm thời gian/RAM và dự
   trù riêng KNN, RF, SVM hiệu chỉnh và DNN trước khi chạy batch; nếu buộc
   phải cap, gắn là pilot. Giữ count từng class, seed, train/inference
   timing, cutoff và metric test theo [ma trận đề án](experiment-plan.md).
4. **Giải quyết SIMARGL và phạm vi XAI.** [Đối chiếu dữ liệu](data-provenance-and-holdout.md)
   phân biệt archive public `LABEL` với nguồn sensor `ALERT` của bàn giao.
   Bản public prepared nhỏ không đại diện full-sensor; 40,26 triệu dòng
   public đã đọc cho thí nghiệm riêng không chứng minh sẵn schema E1.
   Nếu không có bản sensor, ghi giới hạn và chốt protocol public riêng
   trước khi báo kết quả. Sau đó mở rộng E5/E6 theo lớp, giai đoạn, seed
   và nguồn; đo máy sạch từ đầu. Đừng gọi demo là production hoặc khẳng
   định đã nghiệm thu trước khi chốt tải, chất lượng và bộ dữ liệu bắt buộc.

**Yêu cầu cho agent tiếp nhận:** Đọc file này và checklist trước khi sửa;
giữ một nhánh, không tự merge `main`, không tải dữ liệu/model lên repo.
Mỗi cập nhật ghi rõ đã chạy gì, split nào, bao nhiêu dòng/ngày, phép thử
nào còn dở, và dẫn link evidence. Ưu tiên hoàn tất đường kiểm chứng thay
vì tạo thêm nhánh, đổi kiến trúc, hoặc mở rộng tính năng.
