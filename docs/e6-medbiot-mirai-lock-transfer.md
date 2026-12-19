# MedBIoT Mirai lock: transfer Stage 1 bổ sung

**Ngày chạy:** 20/12/2026. Đây là transfer hậu kiểm, bổ sung sau các phép
external audit trước đó. Nó nằm ngoài mẫu số E1/E6, không đổi lựa chọn của
người dùng giữ SIMARGL2021 public v1 `LABEL` làm nguồn chính, và không phải
holdout xác nhận độc lập.

## Nguồn, protocol và cổng score-blind

Nguồn là MedBIoT fine-grained PCAP do Tallinn University of Technology công
bố. Trang chính mô tả các file raw được tách theo benign/malware, giai đoạn
botnet và thiết bị; nhãn gắn theo capture/source, không phải adjudication độc
lập từng flow của dự án này ([mô tả MedBIoT](https://cs.taltech.ee/research/data/medbiot/),
[danh sách PCAP malware](https://cs.taltech.ee/research/data/medbiot/fine-grained/raw_dataset/malware/),
[danh sách PCAP benign](https://cs.taltech.ee/research/data/medbiot/fine-grained/raw_dataset/normal/)).

Protocol chọn trước một cặp cùng thiết bị lock và scenario Mirai:
`mirai_leg_lock.pcap` và `mirai_mal_CC_lock.pcap`. Protocol cùng amendment
được lưu tại [protocol](medbiot-mirai-lock-transfer-protocol-20261220.md) và
[amendment](medbiot-mirai-lock-transfer-protocol-amendment-20261220.md).
PCAP tải về đúng byte count publisher: 22.084.341 benign và 41.959.188 attack.
CICFlowMeter 4.0 trích xuất trong Docker `xai-ids:cyberflow-cfm` (Java
Temurin 8u452, 2 CPU, RAM giới hạn 7 GiB). Log CFM đếm thêm dòng CSV header;
amendment score-blind yêu cầu logged count = data rows + 1. Cổng qua với
43.685 benign và 382 attack rows, tất cả đều có đủ 15 feature hữu hạn. Không
có duplicate vector 15-feature giữa hai file. Không dùng cột nhãn do CFM xuất.
Receipt [preflight JSON](results/e6-medbiot-mirai-lock-preflight-20261220.json)
ghim hash source, PCAP, CFM CSV/log, runner và protocol.

## Model và kết quả

Chấm đủ năm CICIDS2017 Stage 1 LightGBM model seeds 42–46 đã lưu. Mỗi model
dùng đúng ngưỡng E1 đã chọn trên validation và max-absolute scaling khớp
bundle nguồn; không refit, không chỉnh threshold, không fit scaler trên target.
Runner replay xác nhận source model score arrays/metrics còn khớp receipt E1.
Mỗi PCAP chỉ có một lớp publisher nên kết quả được giữ theo file; không gộp
hai file thành confusion matrix hay AUC chung.

| Capture | Label publisher | Support | Metric theo seed (mean ± sample SD) |
|---|---|---:|---:|
| Mirai lock benign | Benign | 43.685 | FPR **20,35% ± 44,36 điểm %** |
| Mirai C&C lock | Attack | 382 | FNR **29,32% ± 0,26 điểm %**; Recall **70,68% ± 0,26 điểm %** |

Biến thiên FPR đến từ seed 43: FPR là **99,70%**, trong khi bốn seed còn lại
nằm trong khoảng **0,42–0,59%**. Vì vậy trung bình FPR che một operating-point
failure nghiêm trọng ở một source seed. FNR trên file C&C hẹp hơn qua seed,
nhưng chỉ mô tả 382 flow được gán nhãn theo capture. AUC trên từng file không
xác định được vì mỗi file chỉ chứa một lớp. Seed là biến thiên model, không
phải số capture độc lập.

Inference thuần model trong container CPU đo khoảng 0,0033–0,0047 ms/row trên
benign file và 0,0070–0,0085 ms/row trên attack file. Con số này không gồm
PCAP parsing, CICFlowMeter, queueing, XAI hay live sensor I/O; không dùng làm
SLA/throughput production.

Per-seed confusion counts, threshold/model/source hashes, score hashes,
latency và giới hạn nằm trong [transfer receipt](results/e6-medbiot-mirai-lock-transfer-20261220.json).
Raw PCAP, CFM CSV và row-level score vectors chỉ ở `.local/`. Có thể tái tạo
gate bằng `PYTHONPATH=Framework python3 scripts/audit_medbiot_mirai_preflight.py`;
chạy lại CFM bằng `bash scripts/run_medbiot_mirai_cfm.sh`, sau đó chấm lại qua
`scripts/local.sh` bằng image `xai-ids:benchmark`, 2 CPU/7 GiB,
`--out /work/medbiot-mirai-lock-20261220/transfer.json`,
`--score-dir /work/medbiot-mirai-lock-20261220/target-scores-local-only` và
image ID `sha256:a8da8ddb118d6c18bd2bb07c28dc324264404071e1ea11274b4dc98a4bb0b3f5`.
Raw features/score vectors giữ trong `.local/runs/`; không cần đưa chúng vào Git.

## Mô tả dịch chuyển feature sau scoring

Sau khi xem metric transfer, một audit mô tả hậu nghiệm so sánh CICIDS E1
`X_train` (đã MaxAbs-scale bằng tham số fit trên train) với các flow MedBIoT
đã áp đúng scale nguồn. PSI từng feature dùng decile cutpoint chỉ từ source
train và pseudocount `1e-6`; không dùng nhãn target, và không ảnh hưởng score,
ngưỡng hoặc protocol. Benign lock có PSI cao nhất ở
`Init_Win_bytes_backward` (**18,00**) và `Init_Win_bytes_forward` (**16,59**);
Mirai C&C có PSI cao nhất ở `Subflow Fwd Bytes` (**9,53**) và `Destination
Port` (**8,46**). Các PSI lớn cho thấy phân phối biên khác mạnh trong cách
chia bin này; chúng không xác định feature nào gây lỗi seed 43, không kiểm tra
dịch chuyển đa biến và không chứng minh quan hệ nhân quả. Vì phép chọn được
thực hiện sau khi thấy metric, đây chỉ là mô tả hậu kiểm. Công thức, source
hashes, runtime và toàn bộ feature summary ở [shift receipt](results/e6-medbiot-mirai-lock-shift-20261220.json);
có thể tái tạo bằng `scripts/local.sh` với image `xai-ids:benchmark` và
`scripts/audit_medbiot_mirai_shift.py`.

## Diễn giải

Kết quả cho thấy CICIDS operating point không chuyển ổn định sang nguồn
MedBIoT này: bốn seed giữ FPR benign thấp, seed 43 báo gần như toàn bộ benign
flow thành alert; recall C&C attack khoảng 70,7%. Đây là dấu hiệu transfer
fragility cần giữ trong phần giới hạn và nghiên cứu tiếp theo. Do class label
được gán ở mức PCAP, lớp bị confound với capture, thiết bị và kịch bản; các số
FPR/FNR là diagnostic trên file publisher, không phải ước lượng flow-level
ground truth hoặc workload prevalence. Kết quả không chứng minh generalization
trên quần thể capture, faithfulness của XAI, SOC utility, hay triển khai live.
