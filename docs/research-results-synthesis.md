# Tổng hợp kết quả nghiên cứu XAI-IDS

**Mốc bằng chứng: 13/12/2026. Trạng thái: bản tổng hợp kết quả hiện có, chưa nghiệm thu toàn bộ đề án.** Tài liệu nguồn, protocol và số liệu từng phép vẫn là căn cứ gốc; trang này giúp đọc nhanh kết quả và điều kiện còn mở. Không gộp pilot, ma trận full, holdout theo ngày và chuyển nguồn thành một loại bằng chứng.

## Kết luận chính

1. Pipeline hai tầng và Core CLI chạy được trên CPU local từ dữ liệu nguồn cho NSL-KDD và CICIDS-2017. Bộ kiểm phần mềm hiện tại đạt **175 test**. Demo mixed/clear, review flag, JSON/HTML và công bố quyết định trước XAI đã được kiểm.
2. Ở các split theo dòng đã đo, Stage 1 đạt mục tiêu FPR 1% trên validation nhưng FPR test NSL tăng lên **8,44%**; CICIDS có **13/35** lượt vượt 1% ở test. CICIDS giữ ngày cho FNR cao, và chuyển nguồn 2017→2018 bỏ sót hầu hết Attack. Vì vậy validation không đủ dự báo khả năng tổng quát hóa.
3. E2 cho thấy LightGBM attack-only đạt macro-F1 test cao nhất ở cả hai bộ trong ngân sách đã đo; TabNet+k-Means SMOTE có thể cải thiện một số lớp hiếm nhưng không thắng ổn định toàn bộ. E3 cũng không cho thấy hai tầng luôn hơn baseline một tầng.
4. E5 có coverage một seed trên tất cả alert NSL/CICIDS; global XAI hiện có thêm trên toàn bộ hai test split seed 42. E6 cho thấy LIME chuẩn kém baseline hằng trung bình trên các tập lân cận thật đã chọn; không thể xem giải thích là nguyên nhân.
5. E1 chính vẫn **70/105**. Người dùng chốt giữ SIMARGL2021 trong mẫu số nghiệm thu và báo SIMARGL2022 riêng. Nguồn public 2021 đã audit có nhãn `LABEL`, khác sensor `ALERT` trong handoff; strict holdout chỉ có 39 vector Attack mới, toàn Port Scanning. Nguồn sensor 2022 khớp schema và support của kế hoạch nhưng không được tính thay 2021.

## Kết quả theo thực nghiệm

### E1 · chọn bộ phân loại Stage 1

NSL-KDD đã chạy **35/35** lượt full (7 mô hình × seed 42–46). Mọi mô hình vượt FPR test 1%; LightGBM có FPR **8,44%**, FNR **17,62%** trên 22.544 dòng test. CICIDS-2017 đã chạy **35/35** trên 925.918 dòng đã lọc/bỏ trùng; 13 lượt vượt FPR test 1%. RF có FPR **0,9863%**, FNR **0,0155%** trung bình; LightGBM có FPR **1,0281%**, FNR **0,0078%**. Đây là split ngẫu nhiên theo dòng, không phải giữ ngày.

SIMARGL public 2021 đã audit đủ **40.263.811** dòng, nhưng phần kiểm giữ theo thời gian còn 39 vector Attack test mới và 75 vector Attack validation strict, đều là Port Scanning. DoS chỉ ở part train. Một baseline LightGBM strict cho FPR **1,1975%**, FNR **76,92%** trên các vector test mới; nếu đếm theo tần suất dòng nguồn, FPR lên **95,31%**. Do đó bộ này không cung cấp hỗ trợ test đủ lớp cho yêu cầu per-class FNR. SIMARGL2022 v1 đã xác minh độc lập; preprocessing row split khớp support kế hoạch (Normal 1.233.791, DoS 4.606, Port Scanning 118 trong train) nhưng theo quyết định người dùng được báo riêng.

### E2 · phân loại dạng tấn công, oracle

Đủ **40/40** lượt: hai dataset × năm seed × bốn cấu hình. Macro-F1 test mean ± SD của TabNet+k-Means SMOTE là **0,5882 ± 0,0721** trên NSL và **0,6676 ± 0,0418** trên CICIDS; LightGBM attack-only lần lượt **0,7000** và **0,9815**. NSL U2R support 67: recall mean **56,72%** với TabNet+k-Means SMOTE, **46,27%** với LightGBM. CICIDS Infiltration support 11: các mean recall đều cao nhưng precision/F1 biến động mạnh do support nhỏ. Ghi rõ fallback SMOTE thực tế theo seed/lớp.

### E3 · toàn hệ hai tầng

Đủ **40** báo cáo cấu hình/dataset/seed. Ở NSL, macro-F1 test mean của hai tầng là **0,6188** (TabNet) và **0,6753** (LightGBM attack-only), thấp hơn LightGBM một tầng **0,7106**. Ở CICIDS, lần lượt **0,5283** và **0,6000**, so với LightGBM một tầng **0,6447**. Gate hai tầng có FPR test NSL **8,444%** và CICIDS **1,028%** theo các split tương ứng. Ngưỡng chọn trên validation; không ép lại test về 1%.

### E4 · tải review và lỗi lớp hiếm

Cutoff được fit trên validation và chỉ gắn cờ, không xóa alert. Ở mức mục tiêu review 10%, CICIDS gắn cờ **10,27%** alert test, thu hồi **57,69%** báo giả với precision báo giả **57,05%**. NSL phải xem lại **29,52%** alert để thu hồi **38,00%** báo giả; precision báo giả **9,62%**, gần mức nền 7,20%. Chưa có mức tải chung/SLA được chấp nhận cho nguồn mới.

### E5–E6 · XAI

E5 seed 42 giải thích đủ **11.392/11.392** cảnh báo NSL và **25.827/25.827** CICIDS bằng TreeSHAP, TabNet masks và LIME tầng 2. E6 trên lân cận validation thật (30 NSL, 42 CICIDS; năm seed mô hình) cho MAE LIME chuẩn **0,407** so với baseline hằng **0,308** trên NSL, và **0,453** so với **0,139** trên CICIDS. Đây là kiểm độ trung thành cục bộ Stage 2 trên mẫu cân bằng, không đo chất lượng phát hiện hoặc quan hệ nhân quả.

Global TreeSHAP/masks chạy trên toàn bộ test seed 42: NSL **22.544 dòng**, 11.392 qua gate, sai số additivity tối đa `4,18e-14`; CICIDS **277.776 dòng**, 25.827 qua gate, `8,53e-14`. TabNet masks được tổng hợp theo lớp thật và lớp dự đoán; lớp support thấp (U2R 67, Infiltration 11) có thứ hạng bất định. Interventional TreeSHAP được loại khỏi cấu hình mới sau khi sai lệch 0,186 raw-margin ở một mẫu NSL ngoại lệ; path-dependent TreeSHAP dùng cover từ train và vượt kiểm cộng toàn split.

Benchmark async trên batch demo 4 dòng, ba lần mỗi chế độ: thời gian median tới quyết định khoảng **3,3–3,6 giây** do bao gồm process startup, bundle verify, model load và I/O; giải thích thêm khoảng **1,6–1,7 giây** sau khi JSON sớm được ghi. Đây không phải SLA hoặc benchmark tải đồng thời.

## Core và tái lập local

Đã train seed 42 từ đầu cho Core NSL-KDD và CICIDS-2017. Trên test, NSL macro-F1 hai tầng **0,62549**; CICIDS **0,55167**. Kết quả CICIDS là một lượt xác nhận Core theo split dòng, không cộng vào 35 lượt E1. Runtime Docker CPU và lệnh chạy ở [local-runtime.md](local-runtime.md); metrics, hash bundle/đầu vào, timing và global reports ở [core-local-cpu.md](results/core-local-cpu.md). Source/archive, model bundles, raw CSV và row-level outputs ở ngoài Git.

E2 downstream nay kiểm receipt v2 và hash trước khi nạp model. `--retry-incomplete` chỉ di chuyển job chưa có receipt hoàn tất sau khi manifest khớp, giữ log/checkpoint cũ và bắt đầu lại cùng seed/ngân sách. Full suite: `scripts/local.sh run python -m pytest -q -p no:cacheprovider` → **175 passed** (33,15 giây, 4 warning từ SciPy/TabNet).

## Trạng thái nghiệm thu

| Hạng mục | Trạng thái |
|---|---|
| P0 | Chưa tái lập được log từng seed/checkpoint và provenance đủ để xác minh kết quả bàn giao. |
| E1 | 70/105 lượt full ở NSL/CICIDS. 35 lượt SIMARGL2021 còn mở; SIMARGL2022 báo riêng. |
| E2–E4 | Có ma trận NSL/CICIDS nhiều seed; chưa chứng minh chuyển capture/nguồn. |
| E5–E6 | Có alert coverage và global XAI một seed; E6 có bằng chứng bất lợi cho LIME nhưng chưa đủ mọi seed/lớp/bộ/tầng. |
| Core | Đã chạy local trên NSL/CICIDS, chưa có SIMARGL raw hoặc live, chưa có SLA. |
| P8 | Có đủ bằng chứng để viết kết quả có cả thuận lợi và bất lợi; chưa có bản luận văn/báo cáo nghiệm thu được phê duyệt. |

Xem [checklist nghiệm thu](acceptance-checklist.md), [theo dõi tiến độ](project-status.md), [đối chiếu yêu cầu tài liệu bàn giao](local-research-checklist.md). Các kết quả tại đây không được dùng để tuyên bố hoàn tất đề án khi các mục mở còn lại chưa được giải quyết hoặc ghi nhận là giới hạn được nghiệm thu.
