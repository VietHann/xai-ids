# Chạy lại CICIDS-2017 từ 8 CSV đến báo cáo giải thích

CLI nghiên cứu offline, **không dùng checkpoint cũ**. Một cấu hình:
LightGBM tầng 1 → TabNet attack-only + k-Means SMOTE tầng 2 → TreeSHAP,
masks và LIME. Cài môi trường CPU như [Core NSL](core-nsl-reproduce.md).
Dùng 8 file CICIDS-2017 flow CSV định dạng benchmark mà preprocessor đã
kiểm, không PCAP và không nhận CSV CICIDS 2018.

```sh
python Framework/cic_core.py train \
  --raw-dir /path/to/8-cicids2017-csvs \
  --out ./cic-bundle --seed 42 --threads 2
```

Thư mục output phải mới hoặc rỗng cho lượt mới. Nếu bị ngắt, giữ output và
chạy lại lệnh cùng tham số với `--resume`; stage đã hoàn tất chỉ được dùng
lại khi hash/receipt khớp. Stage 2 TabNet giữ checkpoint epoch khi inventory
an toàn và tiếp tục sau khi kiểm lại identity của dữ liệu sau resampling,
recipe, seed, runtime và source. Checkpoint thiếu/hỏng/không khớp được giữ
trong `.recovery/` rồi Stage 2 chạy lại từ đầu; các stage khác chỉ resume ở
ranh giới stage. Xem [receipt kiểm resume](results/core-tabnet-resume-recheck-20261220.md).
Tái lập split cố định theo dòng 60/10/30 từ tập đã
lọc/bỏ trùng. MaxAbs fit chỉ từ train và áp tới các tập còn lại; không
resample trước khi chia. Chỉ TabNet tầng 2 cân bằng attack train; val/test
giữ tự nhiên. Giữ kế hoạch ngân sách E2, trần danh nghĩa 1.600 bước tối
ưu, và chọn ngưỡng gate theo FPR validation ≤1% trước đánh giá test.

```sh
python Framework/cic_core.py detect-and-explain \
  --bundle ./cic-bundle --input-csv ./cic2017-features.csv \
  --out-json ./demo/alerts.json --out-html ./demo/alerts.html \
  --max-explained 2
```

Đầu vào là [15 cột số CICIDS 2017 chưa chuẩn hóa](core-cicids-raw-csv.md).
Thêm `--use-alert-id` nếu có cột ID riêng đúng tên. Cột `Label`, timestamp,
cột thừa và alias CICIDS 2018 bị từ chối. Nếu không có alert, không gọi
TabNet hay XAI; khi có cap, vẫn ghi quyết định cho toàn bộ dòng.

`bundle.json` là dấu huấn luyện hoàn tất và chứa hash, seed, version và
danh sách artifact cần giữ. `evaluation.json` là test toàn bộ split, không
phải kết quả từ vài dòng demo. Tệp cần giữ có cả phần train cho background
LIME và metadata phục vụ kiểm chứng, chưa phải production bundle gọn.
Bundle do mình tạo/tin cậy mới được sử dụng: hash giúp phát hiện không khớp,
không phải chữ ký xác thực pickle hoặc checkpoint từ bên ngoài.

## Kiểm chứng seed 42 trên CPU

- Train từ đủ tám CSV, **925.918** dòng sau lọc và bỏ trùng. Split chính
  xác: 555.550 train, 92.592 validation, **277.776 test**. Ma trận và nhãn
  ba split bằng hệt lượt E3; không đọc checkpoint cũ trong train.
- Ngưỡng chọn trên validation: **0,00172421405**. FPR validation **0,9969%**
  (846/84.862), FNR **0,0129%** (1/7.730). FPR test **1,0370%**
  (2.640/254.587), FNR **0,0086%** (2/23.189); macro-F1 hai tầng **0,5497**.
  (Tỷ lệ báo giả test nhỉnh hơn 1%.) Đây là split **theo dòng**, không
  phải bằng chứng đổi ngày. [Kiểm tách ngày](cicids-day-baselines.md) cho
  thấy tỷ lệ bỏ sót cao ở nhiều fold.
- TabNet chạy 6 epoch, ước tính 1.548 bước tối ưu. So với E3, điểm Stage 1
  mới lệch tối đa **1,24 × 10⁻¹²**; không có khác biệt quyết định khi mỗi
  model dùng đúng ngưỡng validation của mình. Nếu gắn ngưỡng cũ vào model
  mới, một dòng ở mép ngưỡng đổi quyết định trong mỗi tập. Vì vậy phải
  đi cùng nhau: checkpoint mới và ngưỡng chọn cho chính checkpoint đó.
- Chép 19 file manifest liệt kê và `bundle.json` sang thư mục mới. Hai
  cảnh báo mẫu chạy tới JSON/HTML; file 2 dòng không cảnh báo không nạp
  TabNet. Bundle NSL cũ vẫn chạy được trên CLI NSL. **132 test đạt.**

[Số liệu kiểm chứng tổng hợp](results/core-cicids-reproduce.json). Không
công bố model, dữ liệu CSV demo hay alert IDs.

## Kiểm lại CLI từ bundle đã có ngày 19/12/2026

`Framework/cic_core.py detect-and-explain` chạy trong Docker CPU trên CICIDS
seed 42 bằng bundle đã copy không hard link. Mixed 4 dòng cho 2 alert, 2
giải thích JSON/HTML; clear 2 dòng cho 0 alert, 0 explanation và
`stage2_ms=0`. Hai tệp demo được chọn theo quyết định gate, không đọc nhãn.
Đây là kiểm tra luồng CLI, không phải đánh giá mô hình. Hash bundle, input,
mã và output cùng lệnh đầy đủ ở
[receipt](results/core-cicids-cli-post-audit-20261219.json).

Trên source ZIP hiện hành commit `3c00c34`, đã chạy lại mixed 4/2 alert/2
explanation và clear 2/0 alert/0 explanation bằng bundle CICIDS seed 42 hiện có.
Hash source ZIP, code, bundle, input và output được ghi chung tại
[biên nhận E2E ba benchmark](results/core-three-benchmark-final-source-zip-e2e-20261222.json);
đây là software smoke test, không phải đánh giá chất lượng.
