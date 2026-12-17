# Tái lập Core CPU local và kiểm XAI toàn cục

Rerun clean-room tiếp theo ngày 17/12/2026 dùng bundle mới và xác nhận
train→detect-and-explain trên cả hai nhánh. Xem
[receipt source/code/runtime/bundle hash](core-nsl-handoff-rerun-20261217.json)
để tách lượt kiểm chứng này khỏi lần chạy seed 42 ngày 13/12 bên dưới.

Chạy ngày 13/12/2026 trong Docker CPU local; máy và cấu hình xem
[local runtime](../local-runtime.md). Đây là bổ sung seed 42 để xác nhận
đường Core, không cộng vào mẫu số các ma trận E1/E2/E3 nhiều seed. Model,
pickle, CSV đầu vào và báo cáo chứa mẫu riêng ở `.local/runs/` (bị Git bỏ
qua); repo lưu hash bundle/đầu vào và báo cáo XAI aggregate.

## Tái lập train, test và CLI

| Bộ | Nguồn và split | FPR/FNR tầng 1 trên test | Macro-F1 hai tầng | Bundle SHA-256 |
|---|---|---:|---:|---|
| NSL-KDD | KDDTrain+ chia train/validation; KDDTest+ giữ nguyên, 22.544 dòng | 8,444% / 17,619% | 0,62549 | `348f7110cd6e48a32d2fb22ac886d9130fb79ea10006d404eddc7efd6fe8988b` |
| CICIDS-2017 | 8 CSV gốc đã xác minh; chia theo dòng 555.550 / 92.592 / 277.776 | 1,0370% / 0,0086% | 0,55167 | `3ca92e4f188b67358e71a6b0b41dfcb7ee614752328b7fbf6f4ed3745c3ed245` |

Ngưỡng Stage 1 chọn riêng trên validation với ngân sách FPR 1%. Kết quả
NSL cho thấy **không đạt 1% FPR trên test**; CICIDS theo dòng cũng nhỉnh
hơn nhẹ. Split theo dòng CICIDS không chứng minh tổng quát hóa theo ngày.
Không chọn lại ngưỡng từ test.

Train CICIDS được dựng lại từ đầu, không nạp checkpoint E3 cũ. CLI chạy
trên CSV đặc trưng đã tách nhãn từ benchmark: batch mixed 4 dòng cho 2
cảnh báo và 2 giải thích; batch clear 2 dòng cho 0 cảnh báo, không gọi
Stage 2/XAI. Demo xác nhận các nhánh vận hành, không phải đánh giá chất
lượng từ mẫu nhỏ.

### Diễn tập CLI bổ sung ngày 14/12/2026

Chạy lại `scripts/nsl_demo.py` với bundle seed 42 sau khi sao chép từng file
độc lập (không giữ hardlink) sang thư mục sạch. Bản staging gốc có một file
manifest liên kết cứng với archive đầu vào Colab; verifier từ chối đúng theo
quy tắc an toàn `st_nlink == 1`. Sau khi đóng gói thành bản độc lập, kiểm
bundle thành công và CLI xuất đủ JSON/HTML: mixed **4 dòng, 2 alert, 2 giải
thích**; clear **2 dòng, 0 alert, 0 lượt Stage 2**. Thời gian process từ
đầu đến `detection_ready` là 2.128 ms cho mixed và 339 ms cho clear; đây
không phải SLA hoặc phép đo trên hệ thống giữ model nóng.

Bundle SHA-256 giữ nguyên `348f7110cd6e48a32d2fb22ac886d9130fb79ea10006d404eddc7efd6fe8988b`;
file test được bundle khóa có SHA-256
`fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84`.
CSV, JSON và HTML từng dòng chỉ nằm trong `.local/runs/final-audit-nsl-demo-retry/`
và không đưa vào Git.

Lệnh chính dùng để tái lập:

```sh
python3 scripts/acquire_nsl.py
scripts/local.sh run python Framework/nsl_core.py train \
  --train-file /data/nsl-kdd/KDDTrain+.txt \
  --test-file /data/nsl-kdd/KDDTest+.txt --out /work/nsl-seed42 \
  --seed 42 --threads 2
python3 scripts/acquire_cicids.py
scripts/local.sh run python Framework/cic_core.py train \
  --raw-dir /data/cicids-2017 --out /work/cic-seed42 --seed 42 --threads 2
```

## Trả kết quả phát hiện trước XAI

Benchmark chạy ba cặp tuần tự trên cùng CSV 4 dòng, mỗi phép trong tiến
trình mới. Thời gian đến JSON quyết định gồm khởi chạy, kiểm bundle, nạp
mô hình và I/O; độ phân giải polling 10 ms. Bảng ghi median của ba lần,
không phải SLA hay thông lượng tải đồng thời.

| Bộ | Chế độ | Đến quyết định | Đến hoàn tất | Thời gian sau JSON quyết định |
|---|---|---:|---:|---:|
| NSL-KDD | Chỉ phát hiện | 3.640 ms | 4.189 ms | 549 ms |
| NSL-KDD | Công bố rồi giải thích 2 alert | 3.569 ms | 5.225 ms | 1.669 ms |
| CICIDS-2017 | Chỉ phát hiện | 3.318 ms | 3.853 ms | 535 ms |
| CICIDS-2017 | Công bố rồi giải thích 2 alert | 3.427 ms | 5.091 ms | 1.626 ms |

Ở phép giải thích, median stage-1 là 2,2 ms NSL / 2,5 ms CICIDS; Stage-2
10,5 / 17,0 ms; TreeSHAP 112 / 155 ms; TabNet masks 5,8 / 5,5 ms; LIME
151,8 / 41,1 ms. Thời gian XAI toàn phần còn gồm chuẩn bị và nạp background.
JSON phát hiện sớm và báo cáo cuối được đối chiếu quyết định, ID và lớp
giống nhau qua các lần chạy.

## Global XAI theo lớp, test seed 42

TreeSHAP giải thích raw margin bằng `tree_path_dependent`; LightGBM tree
cover lưu số liệu huấn luyện trên nhánh. So sánh interventional trước đó
cho sai lệch 0,186 raw-margin ở một dòng NSL có giá trị cực đoan. Cấu hình
path-dependent khôi phục additivity trên toàn split, tối đa
`4,18e-14` NSL và `8,53e-14` CICIDS. Đây là lý do đo được cho việc chọn
thiết lập; không tắt kiểm cộng.

| Bộ | Test rows | Qua gate | Sai số additivity tối đa | Thời gian tính global |
|---|---:|---:|---:|---:|
| NSL-KDD | 22.544 | 11.392 | `4,18e-14` | 22,2 s |
| CICIDS-2017 | 277.776 | 25.827 | `8,53e-14` | 167,1 s |

Báo cáo aggregate chứa ranking theo lớp thật toàn tập, theo lớp thật qua
gate, và TabNet masks theo lớp thật/lớp dự đoán. Support nhỏ được giữ
nguyên (ví dụ U2R 67 dòng, Infiltration 11 dòng); thứ hạng của nhóm ít
mẫu có độ bất định cao. Giao top-5 với bảng XAI-IDS 2024 chỉ là đối chiếu
mô tả giữa các split/model, không phải bằng chứng độc lập hay mục tiêu
tối ưu.

- [Global XAI NSL seed 42](core-local-global-nsl-seed42.json)
- [Global XAI CICIDS seed 42](core-local-global-cicids-seed42.json)
- [Đánh giá local XAI và lệnh benchmark](../local-xai-evaluation.md)

Phép này mới xác nhận một seed cho mỗi bộ. Ma trận E1 đã đủ 105/105 lượt;
35 lượt SIMARGL chạy trên archive public 2021 v1 `LABEL` theo quyết định
ngày 13/12/2026. Xem [bảng E1, hash và giới hạn](../simargl-public-e1-full.md).
Sensor SIMARGL2022 vẫn báo riêng. Đây chưa phải nghiệm thu P5/P6 đủ seed,
chưa đánh giá KernelSHAP toàn cục cho TabNet, và chưa có kiểm chuyển capture
đủ lớp.

**Cập nhật sau lượt Core này:** câu “chưa đánh giá KernelSHAP toàn cục cho
TabNet” ở trên phản ánh thời điểm chạy Core seed 42. Sau đó đã chạy full
KernelSHAP ranking census trên toàn bộ alert theo từng gate, đủ seed 42–46
cho NSL-KDD và CICIDS-2017; xem [báo cáo census và receipts](../e5-kernelshap-census.md).

Core SIMARGL2021 public-LABEL Stage 1 được bổ sung sau đó; xem
[runbook và kết quả riêng](../core-simargl-reproduce.md).
Kết quả census không thay đổi phạm vi của lượt Core ở tài liệu này.

Các timing ở mục “Trả kết quả phát hiện trước XAI” là benchmark **đồng bộ**
ngày 13/12, trong đó JSON quyết định chỉ được ghi sớm hơn khi cùng process
tiếp tục giải thích. Sau đó Core có tùy chọn detached Docker worker; xem
[job receipt, kiểm success/failure, tải đồng thời và giới hạn SLA](../core-async-xai.md).
Đối chiếu mô tả RQ5 với bảng top-5 trong bài XAI-IDS được lưu riêng ở
[bảng theo lớp](../rq5-feature-reference.md).
