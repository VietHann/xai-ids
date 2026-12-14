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

## Kiểm chứng local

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
- Full suite: **213 passed**, 4 warning SciPy/TabNet, 39,65 giây. Các lượt này
  dùng CPU. CUDA không khả dụng trong image Core local.

Receipt, input demo mở rộng và report từng dòng nằm ở
`.local/runs/core-async-check-20261214/`, thư mục Git-ignored. Chạy nền không
chuyển việc tính XAI lên GPU và không làm tăng tốc inference; nó cho phép
consumer nhận quyết định trước rồi theo dõi report giải thích hoàn chỉnh.
