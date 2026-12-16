# Core XAI chạy nền

Core có tùy chọn `--async-xai` cho `detect-and-explain`. Detection chạy trước và
ghi `--detections-json`; CLI trả quyền điều khiển sau khi file này sẵn sàng,
còn worker Docker tiếp tục tạo JSON/HTML đầy đủ giải thích. Đây là tách thời
điểm phục vụ alert khỏi XAI, không giảm tổng lượng tính toán.

```sh
scripts/local.sh run python Framework/nsl_core.py detect-and-explain \
  --bundle /work/nsl-bundle --input-csv /work/input.csv \
  --detections-json /work/run/decisions.json \
  --job-status-json /work/run/job.json --async-xai \
  --out-json /work/run/report.json --out-html /work/run/report.html \
  --max-explained 20

scripts/local.sh xai-status /work/run/job.json
scripts/local.sh xai-stop /work/run/job.json
```

Các output phải là đường dẫn mới trong `/work`. Receipt JSON theo dõi bundle,
input, seed, container, hash file và thời điểm từng phase; trạng thái kết thúc
là `completed`, `failed`, `cancelled` hoặc `interrupted`. Worker lỗi ghi lý do
vào receipt; worker biến mất trước trạng thái cuối được đánh dấu `interrupted`
khi gọi `xai-status`.

## Benchmark đồng thời

Runner [`scripts/benchmark_core_async_xai.py`](../scripts/benchmark_core_async_xai.py)
đo detect-only lúc rảnh, detect-only trong lúc worker XAI còn chạy, response
time tới quyết định ở chế độ async, và toàn bộ lệnh sync. Nó xác nhận các trường
quyết định giống nhau giữa các chế độ. Chạy ví dụ:

```sh
env XAI_THREADS=1 XAI_MEMORY=3g python3 scripts/benchmark_core_async_xai.py \
  --bundle .local/runs/final-audit-nsl-bundle \
  --input-csv .local/runs/final-audit-nsl-demo-retry/mixed.csv \
  --output-dir .local/runs/core-async-benchmark \
  --repeat 100 --repetitions 5 --explain-limit 150
```

Ngày 14/12/2026, trên 400 dòng lặp có kiểm soát (200 alert, 200 non-alert),
Docker 1 CPU/3 GiB, cùng bundle NSL seed 42:

| Đo lường | Kết quả |
|---|---:|
| Detect-only lúc rảnh, n=5 | median 5,81 s; p95 5,98 s |
| Detect-only khi XAI worker đang chạy, n=5 | median 6,80 s; p95 7,21 s |
| Tỷ lệ median concurrent / idle | 1,17× (khoảng 17% chậm hơn) |
| Lệnh async trả kết quả detection | 5,12 s |
| Lệnh sync tới khi report XAI hoàn tất | 29,70 s |
| Quyết định giống nhau ở idle/concurrent/async/sync | Có, mọi alert field so sánh khớp |

Cả năm lượt detect đồng thời bắt đầu và kết thúc khi receipt XAI còn ở trạng
thái `running`. Worker giải thích 150 alert và hoàn thành 47,48 giây sau lúc
detection sẵn sàng. Việc trả alert sớm không xóa chi phí XAI; CPU contention
làm detect-only chậm hơn khoảng 17% trong tải thử này. Đây là hệ thống benchmark
trên dữ liệu demo lặp, không phải throughput trên traffic độc lập hay SLA.
Các số chi tiết, thời gian từng lệnh và hash nằm ở
`.local/runs/core-async-benchmark-20261214-r2/benchmark.json` (Git-ignored).

## Smoke test và giới hạn

Ngày 14/12/2026, chạy bằng image Docker CPU, bundle Core NSL-KDD seed 42 và
input demo đã có:

- 4 dòng: 2 alert, 2 non-alert. Các trường quyết định của cả hai alert khớp
  với bản sync từng giá trị; receipt đi qua `detecting → explanations →
  completed` và cuối cùng ghi 2/2 giải thích cùng hash JSON/HTML.
- 40 dòng lặp từ cùng demo (20 alert): receipt kết thúc với 20/20 giải thích.
  Thời gian nội bộ từ lúc worker bắt đầu tới quyết định sẵn sàng là 5,34 giây;
  XAI hoàn tất thêm 3,46 giây sau đó. Đây là smoke benchmark nhỏ, không phải SLA
  hay bằng chứng tăng throughput. Thời gian Docker startup và máy chủ không
  được tách riêng.
- Input CSV sai schema tạo receipt `failed`; job không bị treo ở `running`.
- Suite tại lượt benchmark ngày 14/12: **227 passed**, 4 warning SciPy/TabNet, 42,30 giây. Full suite ngày 15/12 đạt **238 passed, 4 warnings** trong 62,12 giây ([receipt lịch sử](results/test-suite-20261215.md)); sau census runner/report đạt **252 passed** ([receipt](results/test-suite-20261215-kernelshap.md)); sau adapter và benchmark Core SIMARGL đạt 261 passed; sau runner E5 Stage 1 LIME đạt **265 passed, 5 warnings** ([receipt lịch sử](results/test-suite-20261216-e5-stage1-lime-resume.md)). Sau class-ID, CIC-UNSW và TRUST Lab suite đạt 280 passed ([receipt](results/test-suite-20261216-trustlab-transfer.md)); suite đầy đủ mới nhất sau khi loại XAI khỏi packet test sinh đạt **292 passed, 4 warnings, 39,37 giây** ([receipt](results/test-suite-20261216-e6-deletion.md)).
  Các lượt này dùng CPU. CUDA không khả dụng trong image Core local.

Receipt, input demo mở rộng và report từng dòng nằm ở
`.local/runs/core-async-check-20261214/`, thư mục Git-ignored. Chạy nền không
chuyển việc tính XAI lên GPU và không làm tăng tốc inference; nó cho phép
consumer nhận quyết định trước rồi theo dõi report giải thích hoàn chỉnh.
