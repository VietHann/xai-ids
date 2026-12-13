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
- **E3–E6:** kiểm dấu vân tay của checkpoint, label map và metadata trước
  khi nạp model. Receipt v2 phải khớp dataset, seed, cấu hình và manifest
  E2. Kiểm thêm hash của `test_proba.npy` khi E6 dùng bảng xác suất đó.
  Với receipt lịch sử, tái lập từ E2 cần đúng split và checkpoint trong
  [audit E3](results/e3-matched/audit.json) và hash E6 khi đọc bảng xác
  suất. Lối vào Core vẫn đọc bundle lịch sử nguyên vẹn từ manifest của
  bundle. Cả hai đường đều dừng khi file hoặc hash cần dùng bị thiếu.
- **Lượt cũ hoặc dang dở:** giữ nguyên thư mục gốc. Không tự thêm hash
  để “hợp thức hóa” kết quả cũ, không tự xóa hay ghi đè lượt có log/model
  nhưng chưa có marker. Dùng một `--out` mới để tái lập theo recipe đã
  khóa; chỉ dùng chung input prepared nếu đúng nguồn và schema. Một
  output cũ khác code, một thư mục không rỗng thiếu manifest, hoặc một
  job đã tồn tại mà thiếu marker hợp lệ sẽ bị từ chối. Chỉ chạy một
  launcher trên mỗi output. Nếu xác minh thất bại, E2 không thay
  `summary.json`; báo cáo đã tồn tại từ trước không phải bằng chứng lần
  kiểm mới thành công. E1 cũng không xuất bảng một phần nếu có job lỗi.
  Các đường dẫn output do matrix quản lý từ chối symlink và file không
  thông thường; không cho phép job trỏ sang thư mục output khác.
- Receipt/hash ở đây **không phải chữ ký số**. Dùng model, pickle, manifest
  và thư mục output từ nguồn tin cậy, không chỉnh trong khi chạy. Các phép
  kiểm này không thay đổi mô hình, cách chia split, ngân sách thực nghiệm
  hay số đo đã công bố; cũng không tự tái lập các lượt lịch sử.

Lệnh nghiên cứu chính vẫn ở [E1](e1-stage1-pilot.md) và
[E2](e2-matched-budget.md). Chạy riêng bộ regression:

```sh
python -m pytest -q tests/test_matrix_identity.py
```
