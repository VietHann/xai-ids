# GeNIS PCAP transfer bổ sung, Stage 1

**Ngày chạy:** 17/12/2026. Đây là phép transfer khám phá bổ sung từ các PCAP
GeNIS sang năm mô hình Stage 1 LightGBM đã train trên CICIDS-2017. Phép này
không đổi mẫu số E1 (SIMARGL2021 public v1 `LABEL`) và không phải bằng chứng
E6, nghiệm thu sensor, hay kiểm chứng production.

## Nguồn và lựa chọn capture

GeNIS công bố PCAPNG cùng các phiên bản flow đã gán nhãn; mô tả dataset và
DOI nằm trong [Zenodo](https://zenodo.org/records/14919237) và bài dữ liệu
[GeNIS: A modular dataset for network intrusion detection and classification](https://doi.org/10.1016/j.dib.2025.111487).
Archive `1-packets.zip` đã được đối chiếu MD5 `5afbceaadfe3c3476f54723434d59b4a`.
Hai PCAPNG lấy từ archive này:

| Capture | Dung lượng | SHA-256 | Nhãn dùng |
|---|---:|---|---|
| `benign-background-activity.pcapng` | 29,711,488 byte | `ad1713f44c4b532d90512136aba3283350a09e7bac717bdd938c54752746282b` | Benign theo tên scenario của publisher |
| `attack-dos-hulk.pcapng` | 165,985,552 byte | `a28c6351e9a7c02db955ce8ce914d108d0d3b5c7d736d1eec367bbd1579709a4` | Dos-Hulk, chỉ trong tuple/window ground-truth |

Capture-pair này được chọn sau preflight để thử quy trình PCAP→flow và
cross-source score. Đây không phải tập holdout đã đăng ký trước; chỉ có một
scenario benign và một lớp attack, nên kết quả không đại diện cho GeNIS nói
chung. License dataset: CC BY 4.0. Raw PCAP và dòng flow không được đưa vào
Git hoặc ZIP bàn giao.

## Trích xuất và gán nhãn

Hai PCAPNG được trích xuất trên Colab G4 bằng CICFlowMeter 4.0. JAR có SHA-256
`dcdf25f5ad920fceecde780b7a241eef746add2abe5483ebf1b45e0219e4e1e2`; thư viện
native jNetPcap có SHA-256
`93d8c8c53a63e448f82e778791a0a725d1345a4c80c9d7334f7c9f8067688a49`.
Extractor tạo 6,969 flow từ capture benign và 61,329 từ capture Hulk.

Capture benign được gán theo scenario publisher. Flow attack chỉ được nhận
nhãn `dos-hulk` nếu source/destination IP, protocol/port theo ground truth
khớp và **toàn bộ** khoảng thời gian flow CICFlowMeter nằm trong một trong hai
window attack; timestamp CFM làm tròn đến giây nên cho phép 0.51 giây. Không
dùng cột nhãn `Label` của CICFlowMeter. Flow attack không khớp hoặc cắt qua
window bị loại, không bị coi là benign. Các dòng có feature/metadata không
hợp lệ cũng bị loại.

| Bước | Benign capture | Hulk capture |
|---|---:|---:|
| Flow đầu vào | 6,969 | 61,329 |
| Bị loại do feature/metadata không hợp lệ | 216 | 18 |
| Ứng viên khớp tuple attack | — | 47,733 |
| Khớp window và được gán nhãn | 6,753 | 47,728 |
| Tuple attack ngoài/cắt window | — | 5 |

Mapped set có 54,481 flow: 6,753 Benign và 47,728 Malicious (toàn bộ là
`dos-hulk`). SHA-256 CSV mapped là
`86a3f0356ba1a7f2663677218dfca6fcd835d5c35d7a4cb94bdfaac2f06275d3`.
Receipt chi tiết về nguồn, extractor, window và số dòng được giữ local tại
`.local/runs/genis-preflight/geNIS-join.json`; không đưa row-level data vào gói.

## Scoring và kết quả

Năm model CICIDS-2017 seed 42–46 được nạp từ artifact đã dùng cho transfer
IoT-23. Trước khi chấm GeNIS, replay độc lập trên 2,498 flow IoT-23 Capture 8
đã khớp toàn bộ các metric per-seed trong receipt nguồn. SHA-256 từng model
được kiểm lại. Input dùng cùng bảy feature chung và source-only max-absolute
scales; mỗi cutoff được giữ nguyên từ validation CICIDS-2017 với giới hạn FPR
1%. Không fit, chỉnh threshold hay chọn model bằng nhãn GeNIS.

| Metric trên 5 seed | Mean ± SD mẫu |
|---|---:|
| FPR trên 6,753 flow benign | 0.1096% ± 0.0132% |
| FNR trên 47,728 flow Dos-Hulk | 84.1162% ± 0.3122% |
| Recall Dos-Hulk | 15.8838% ± 0.3122% |
| ROC AUC | 0.7197 ± 0.0346 |
| Precision | 99.9025% ± 0.0120% |
| Average precision | 0.9440 ± 0.0086 |
| Inference time / flow | 0.00615 ± 0.00059 ms |

AP cao cần đọc cùng prevalence attack 87.6% trong mapped set. Tại threshold
đã khóa, mô hình giữ FPR thấp trên capture benign nhưng bỏ sót khoảng 84.1%
Dos-Hulk flow. Đây là kết quả transfer âm tính về recall, không chứng minh
ngưỡng đạt FPR tương tự trên traffic vận hành. Latency chỉ là đo CPU LightGBM
trên một batch đã trích xuất, không gồm capture, feature extraction hoặc SLA.

JSON per-seed và summary là
[`docs/results/genis-cicids-transfer-20261217.json`](results/genis-cicids-transfer-20261217.json). Phép multi-capture tiếp theo đã chấm thêm brute-force SMB/SSH/FTP và Slowloris; xem [báo cáo và receipts](genis-multicapture-transfer.md).
Runner join và scoring: [`Framework/genis_cfm_join.py`](../Framework/genis_cfm_join.py),
[`Framework/genis_cicids_transfer.py`](../Framework/genis_cicids_transfer.py).

## Giới hạn

- Kết quả được tính trên hai scenario đã chọn sau preflight, không phải
  confirmatory holdout, và không khái quát cho tất cả các lớp/scenario GeNIS.
- Capture-level benign scenario name và ground-truth interval join không tái
  tạo hoàn toàn HERA flow labels do publisher phát hành.
- Chỉ flow nằm trọn trong attack window được gán attack; các dòng còn lại
  trong attack PCAP bị loại. Giới hạn 0.51 giây xử lý độ phân giải timestamp,
  nhưng có thể ảnh hưởng flow gần ranh giới.
- CICFlowMeter 4.0 khác extractor/implementation của CICIDS-2017; feature
  shift và thay đổi định nghĩa flow có thể góp phần vào lỗi transfer.
- Chỉ đánh giá CICIDS-2017 Stage 1 bảy feature. Phép này không xác nhận
  checkpoint E1 15 feature, Stage 2, XAI faithfulness, sensor `ALERT`, capture
  SIMARGL2021, hoặc live/production IDS.

## Tái lập

Sau khi lấy đúng GeNIS PCAPNG và ground-truth CSV, chạy CICFlowMeter 4.0 trên
Colab/Linux để sinh hai flow CSV. Sau đó gọi joiner với artifact đã hash:

```sh
python Framework/genis_cfm_join.py \
  --ground-truth /data/genis-ground-truth.csv \
  --benign-pcap /data/benign-background-activity.pcapng \
  --attack-pcap /data/attack-dos-hulk.pcapng \
  --benign-csv /work/benign_Flow.csv \
  --attack-csv /work/hulk_Flow.csv \
  --extractor-jar /work/cfm.jar \
  --native-library /work/libjnetpcap.so \
  --out-csv /work/geNIS-mapped.csv \
  --out-json /work/geNIS-join.json
```

Scoring runner nhận mapped CSV/receipt, receipt transfer CICIDS nguồn và năm
model đã lưu; từ chối chạy khi hash hoặc schema không khớp:

```sh
python Framework/genis_cicids_transfer.py \
  --mapped-csv /work/geNIS-mapped.csv \
  --join-receipt /work/geNIS-join.json \
  --source-transfer-receipt /work/ctu8-transfer.json \
  --source-model-dir /work/ctu8-models \
  --out-json /work/genis-transfer.json
```
