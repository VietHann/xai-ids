# E1/E2: bảo vệ danh tính bộ dữ liệu và kết quả khi chạy tiếp

**Áp dụng cho lượt chạy mới.** Tên tham số CLI hoặc tên thư mục không đủ
để xác nhận bộ dữ liệu. Trước khi chạy matrix, E1 và E2 đối chiếu tham số
với `meta.json` của thư mục prepared: tên dataset, **thứ tự** nhãn, nhãn
normal được chỉ định và `oversample=none`. E1 hỗ trợ NSL-KDD, CICIDS-2017
bản 7 nhóm và RoEduNet-SIMARGL2021 (3 nhóm; nhóm Malware chỉ khi metadata
bật tùy chọn). E2 chạy NSL-KDD và CICIDS-2017. Xem
[`experiment_identity.py`](../Framework/experiment_identity.py) cho danh
sách chính xác. Đây là kiểm tính nhất quán nội bộ, không chứng nhận nguồn
CSV hay dữ liệu được gắn nhãn đúng độc lập.

- **E1:** mỗi kết quả con phải thực sự ghi đúng dataset, model, seed,
  fingerprint split và các cài đặt chọn ngưỡng/lấy mẫu trước khi tổng hợp.
  Ví dụ, đưa NSL vào `--cicids-2017` sẽ dừng, không ghi thống kê dưới tên CICIDS.
  Không dùng chính tệp `summary.csv` để bỏ qua việc kiểm lại artifact.
- **E2:** Stage 2 ghi tên dataset lấy từ prepared metadata vào metrics của
  mỗi lượt. Runner kiểm lại tên đó, model, seed, chế độ attack-only, taxonomy
  trong label map, số mẫu trước/sau resample, bảng xác suất test và cấu
  hình/giới hạn cập nhật TabNet. Sau khi tất cả qua kiểm, runner mới ghi
  `complete.json` phiên bản 2. Marker ràng buộc manifest, split và mã bằng
  SHA-256 cùng cấu hình thực chạy; danh sách hash bao gồm model
  (`model.joblib` hoặc `model.zip` kèm `model.json`), label map, metrics,
  log resample và `test_proba.npy`. Lúc chạy tiếp, runner tính lại từ
  artifact trên đĩa; **một marker đứng một mình không phải kết quả**.
- **E3:** runner chuẩn bị E3 hiện dùng manifest schema 2, hash cả wrapper
  `e3_prepare.py`, stage runners, data E2, recipe, seed set, ngân sách và số
  luồng. `done.json` có inventory cố định; mọi lần reuse đều băm lại các
  artifact thay vì tin vào sự tồn tại của marker. Output dở được lưu vào
  `.incomplete/`; TabNet giữ checkpoint epoch identity-bound để resume, còn
  Stage 1/LightGBM chạy lại sau khi lưu phần dở. Mặc định chỉ chạy một
  subprocess/two threads trên profile 2 CPU. Manifest v1 không tự được nâng
  cấp; tạo output root mới cho một lần chạy theo recipe mới.
- **E4–E6:** kiểm dấu vân tay của checkpoint, label map và metadata trước
  khi nạp model. Receipt v2 phải khớp dataset, seed, cấu hình và manifest
  E2. Kiểm thêm hash của `test_proba.npy` khi E6 dùng bảng xác suất đó.
  Với receipt lịch sử, tái lập từ E2 cần đúng split và checkpoint trong
  [audit E3](results/e3-matched/audit.json) và hash E6 khi đọc bảng xác
  suất. Lối vào Core vẫn đọc bundle lịch sử nguyên vẹn từ manifest của
  bundle. Các runner/downstream stage giữ hợp đồng cụ thể cho artifact của
  mình; chưa có một manifest byte-level chung cho toàn E3–E6. Các đường chạy
  đều dừng khi file hoặc hash cần dùng bị thiếu.
- **E2 tiếp tục sau gián đoạn:** chạy lại lệnh E2 với đúng output, dữ
  liệu, seed và cấu hình, thêm `--retry-incomplete`. Sau khi xác minh
  manifest, runner chuyển log và output dở vào
  `<dataset>/<model>/.incomplete/<seed>-<id>/files`, còn checkpoint
  TabNet theo epoch được giữ tại job hiện hành. Checkpoint gồm network,
  optimizer, RNG, trạng thái early stopping và lịch sử epoch; receipt
  ràng buộc split sau resampling, seed, recipe, mã nguồn và runtime.
  Runner tiếp tục cùng seed khi identity và checksum khớp; khi không khớp,
  dừng thay vì nạp nhầm trạng thái. E2 LightGBM tiếp tục lại job từ đầu.
  Runner tái sử dụng lượt đã hoàn thành nếu receipt v2 vẫn xác minh được.
  Linux/macOS giữ khóa riêng cho từng thư mục output cho tới khi launcher
  và tiến trình train đã kết thúc.
- **Artifact lịch sử:** thư mục không rỗng thiếu manifest, manifest
  khác dữ liệu hoặc recipe và receipt cũ hoặc lỗi đều cần một `--out`
  mới. Phiên bản launcher ngay trước tính năng retry vẫn được nhận nếu
  chỉ fingerprint của launcher khác và tất cả file recipe còn lại
  giống hệt. Khi xác minh thất bại, runner giữ nguyên bằng chứng cũ và
  `summary.json`. E1 cũng giữ nguyên báo cáo đã có khi một lượt lỗi.
  Các đường dẫn output do matrix quản lý từ chối symlink và file không
  thông thường.
- Receipt/hash ở đây **không phải chữ ký số**. Dùng model, pickle, manifest
  và thư mục output từ nguồn tin cậy, không chỉnh trong khi chạy. Các phép
  kiểm này không thay đổi mô hình, cách chia split, ngân sách thực nghiệm
  hay số đo đã công bố; cũng không tự tái lập các lượt lịch sử.

Lệnh nghiên cứu chính vẫn ở [E1](e1-stage1-pilot.md) và
[E2](e2-matched-budget.md). Chạy riêng bộ regression:

```sh
python -m pytest -q tests/test_matrix_identity.py
```
