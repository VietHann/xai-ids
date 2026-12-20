# Colab replay: E1–E6, 20/12/2026

## Trạng thái bàn giao

Colab A100 đã tạo bộ kết quả offline cho ma trận E1–E5 trên NSL-KDD,
CICIDS-2017 và SIMARGL2021 public v1 `LABEL`; E6 Stage 1 có báo cáo trên cả
ba nguồn. Mẫu số SIMARGL chính vẫn là 35 cấu hình (7 model × 5 seed) trên
SIMARGL2021 `LABEL`. SIMARGL2022 `ALERT` nằm riêng trong các báo cáo transfer
đã có, không gộp vào mẫu số này. Colab E1 là replay ở runtime thứ hai, không
thay thế kết quả E1 canonical đã kiểm receipt.

| Giai đoạn | Artifact hoàn tất |
| --- | --- |
| E1 | 105/105 lượt (3 nguồn × 7 model × 5 seed), manifest và summary CSV |
| E2 | 40/40 lượt CICIDS-2017, receipt và summary |
| E3 | 40 tổ hợp cấu hình/dataset/seed: 30 report JSON cho single LightGBM và hai cấu hình hai tầng; 10 baseline TabNet một tầng được tạo trong lệnh prepare. Bảng canonical có 80 dòng metric: validation + test. |
| E4 | 5 báo cáo/receipt mỗi nguồn NSL-KDD và CICIDS-2017 |
| E5 | 5 seed mỗi nguồn; toàn bộ alert trong từng split test được giải thích |
| E6 Stage 1 | NSL-KDD 150, CICIDS-2017 191, SIMARGL2021 90 anchor; 5 model seed mỗi nguồn |

E5 ghi nhận 56.960 alert NSL-KDD, 129.023 alert CICIDS-2017 và 196.207 alert
SIMARGL đã được giải thích. TreeSHAP additivity error lớn nhất trong E5 nhỏ
hơn `9e-14`. E6 đánh giá fidelity trên vector validation thật lân cận với
anchor; kết quả seed 42 có surrogate R² trung bình 0,308 (NSL-KDD), 0,086
(CICIDS-2017) và 0,126 (SIMARGL). Các giá trị này cho thấy surrogate LIME
không tái hiện ổn định điểm số quanh mọi anchor; không dùng chúng để tuyên bố
faithfulness cao.

Số 30 trong execution plan là số report commands E3 cho single-LightGBM và
hai cấu hình hai tầng. Lệnh prepare còn tạo baseline TabNet một tầng cho 10
dataset/seed và artifacts Stage 1/Stage 2 dùng chung; vì vậy canonical E3 có
4 hệ thống × 2 dataset × 5 seed = 40 tổ hợp, tương ứng 80 validation/test
rows trong [bảng E3](../e3-matched-results.md) và
[`metrics.csv`](e3-matched/metrics.csv). Đây là 30 report commands cộng 10
baseline TabNet, không phải chỉ 30 tổ hợp E3.

## Kết quả E1 chính

LightGBM được chọn làm mốc tóm tắt; các số dưới đây là trung bình qua seed
42–46, threshold được chọn trên validation với mục tiêu FPR tối đa 1%.

| Nguồn | Test FPR | Test FNR | F1 | ROC AUC | Average precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| NSL-KDD | 8,444% | 17,619% | 0,8728 | 0,9609 | 0,9660 |
| CICIDS-2017 | 1,028% | 0,0078% | 0,9465 | 1,0000 | 0,9998 |
| SIMARGL2021 public `LABEL` | 0,982% | 0,0139% | 0,9548 | 0,9998 | 0,9980 |

SIMARGL split có 761.896 train, 126.985 validation và 380.959 test vector.
Test gồm 345.102 Normal và 35.857 Attack; Port Scanning chỉ có 415 mẫu. Ở
LightGBM seed 42 có 3 false negative, toàn bộ thuộc Port Scanning, và 3.370
false positive. Đây là random grouped-vector split, không phải capture/session
holdout.

## Ranh giới giữa replay và kết quả canonical

Canonical SIMARGL E1 receipt ghi LightGBM 4.6.0, scikit-learn 1.6.1,
NumPy 2.4.6, TensorFlow 2.21.0 và Python 3.13.18. Colab replay dùng LightGBM
4.7.0, scikit-learn 1.5.2, NumPy 1.26.4, TensorFlow 2.16.2 và Python 3.12.3;
TensorFlow nhận diện GPU. Feature/label pickle của grouped-vector replay có
SHA-256 trùng với canonical split; `meta.json` khác vì canonical có thêm hai
trường hash mã chuẩn bị. Runtime khác làm một số metric SIMARGL E1 của Ada,
MLP, DNN và các model khác lệch khỏi canonical, nên hai bộ số không được gộp
hay thay thế nhau. LGBM threshold lệch dưới `8e-14` và confusion counts khớp.

E6 SIMARGL replay có cùng anchors, strata, neighbor protocol, metric fidelity,
agreement và stability với JSON canonical; chỉ latency thay theo runtime. Đây
là phép đối chiếu bổ sung, không thay receipt canonical vì E1 manifest và
metadata input SHA khác nhau.

## Cách đọc kết quả và giới hạn

- E1/E5/E6 primary SIMARGL dùng archive public SIMARGL2021 v1 với nhãn
  `LABEL`. Không đổi schema sang `ALERT` và không đưa SIMARGL2022 vào mẫu số.
- E6 chỉ là kiểm tra kỹ thuật offline. Anchor được lấy từ cùng gate seed 42;
  không có capture độc lập, human SOC rating hay SLA. Stage 1 giải thích
  `P(Attack)`, không giải thích subtype của Stage 2.
- E6 protocol validator ban đầu từ chối manifest E1 chỉ vì thứ tự model list;
  kiểm tra đã sửa sang so sánh tập bảy model, vẫn giữ nguyên yêu cầu đủ
  model/seed/options. E5 SIMARGL cũ fingerprint cả source E6 không được E5
  import. Runner nay chỉ nhận legacy manifest nếu hai hash cũ khớp source
  snapshot đã lưu và mọi E1 receipt, input, cấu hình cùng dependency khác khớp
  chính xác; source E6 không còn nằm trong fingerprint E5 mới. Sau sửa, full
  `run_study.py` hoàn tất **59 lệnh, 0 lỗi**. Lượt kiểm nhanh kế tiếp chạy 3
  lệnh và reuse 56 report receipts; log tại `output/logs/run_study-final.log`.
- Colab là A100 runtime; TensorFlow dùng được GPU, nhưng PyTorch trong môi
  trường pin là CPU build và log TabNet xác nhận CPU. Không diễn giải thời gian
  chạy như benchmark GPU.
- Không tự tạo reviewer score. Bộ packet E6 SOC tùy chọn vẫn chưa có người
  chấm; mục này không phải điều kiện của mẫu số nghiên cứu.

## Artifact và provenance

Archive `output/` gồm 2.465 file E1–E6, report/refit receipts và execution
logs. Nó cũng giữ model/checkpoint cùng prediction arrays theo từng mẫu để
tái lập; không có raw PCAP. SHA-256 nằm trong file
`colab-full-replay-20261220.tar.gz.sha256`. Source validator fix nằm
ở `Framework/e6_stage1_real_neighbors.py`; E5 legacy resume fix nằm ở
`Framework/e5_simargl_public.py`. Hai source snapshot dùng để xác minh resume
được giữ trong `docs/source-snapshots/`.

Đây là kết quả tái lập nghiên cứu offline; không phải xác nhận production,
SOC acceptance hoặc hoàn tất các điều kiện nghiệm thu về capture độc lập,
traffic thật và SLA.
