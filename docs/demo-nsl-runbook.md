# Kịch bản demo NSL-KDD trên CPU

**Thông điệp mở đầu:** đây là prototype offline trên CSV đặc trưng, không
phải công cụ đọc PCAP hoặc chặn tấn công live. Demo cho thấy đường đi dữ liệu
và cách đọc báo cáo. Xem [checklist](acceptance-checklist.md) để biết phần
chưa nghiệm thu.

## Chuẩn bị và diễn tập

Từ gốc repo, làm theo [hướng dẫn cài môi trường](core-nsl-reproduce.md).
Dùng NSL-KDD chuẩn, giữ dữ liệu và toàn bộ output cục bộ. Chạy seed 42
trên CPU từ thư mục trống trước buổi demo; thời gian ghi trong báo cáo
là số đo máy kiểm chứng, không phải SLA. Có thể diễn tập sẵn và chiếu phần
detect trực tiếp để buổi trình bày không phụ thuộc thời gian train.

```sh
export NSL_TRAIN=/path/to/KDDTrain+.txt
export NSL_TEST=/path/to/KDDTest+.txt
export RUN=./demo-nsl

python Framework/nsl_core.py train \
  --train-file "$NSL_TRAIN" --test-file "$NSL_TEST" \
  --out "$RUN/bundle" --seed 42 --threads 2
```

Nếu train bị gián đoạn, giữ nguyên thư mục output và chạy lại đúng lệnh với
`--resume`. Resume chỉ tái sử dụng stage đã hoàn tất và khớp receipt SHA
(preprocessing, Stage 1, Stage 2, E3). Nếu TabNet Stage 2 bị ngắt, Core giữ
checkpoint epoch chỉ khi checkpoint có receipt và inventory an toàn; runner
TabNet tiếp tục sau khi kiểm lại hash dữ liệu sau resampling, recipe, seed,
runtime và mã nguồn. Nếu checkpoint thiếu, hỏng hoặc không khớp, dữ liệu dở
được lưu dưới `.recovery/` rồi Stage 2 chạy lại từ đầu. Các stage khác không
checkpoint giữa stage. Thay đổi file nguồn, seed, thread, package hoặc code
làm Core từ chối resume; tạo thư mục output mới cho một cấu hình nghiên cứu
mới. Phép thử ngắt sau hai epoch và đối chiếu xác suất/metadata được ghi trong
[receipt kiểm resume](results/core-tabnet-resume-recheck-20261220.md).

Tạo hai CSV **minh họa**, không phải tập đánh giá: chọn 2 dòng đi qua gate,
2 dòng không qua, và một tệp riêng 2 dòng không qua. Chọn cố ý từ điểm
đã lưu để cả hai nhánh đều xuất hiện. Kiểm hash và chiều dài test trước khi
cắt nhãn; không dùng nhãn để chọn ngưỡng.

```sh
python - <<'PYCODE'
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path("Framework").resolve()))
from nsl_csv_transform import RAW_COLUMNS

root = Path(os.environ["RUN"])
source = Path(os.environ["NSL_TEST"])
bundle = root / "bundle"
report = json.loads((bundle / "bundle.json").read_text())
with source.open("rb") as src:
    if hashlib.file_digest(src, "sha256").hexdigest() != report["source_sha256"]["test"]:
        raise SystemExit("Benchmark test file does not match bundle")
stage = bundle / "experiment" / "nsl-kdd" / "stage1" / f"seed{report['seed']}"
gate = json.loads((stage / "threshold.json").read_text())["threshold"]
p = np.load(stage / "p_attack_test.npy", allow_pickle=False)
with source.open(encoding="utf-8", newline="") as src:
    rows = list(csv.reader(src))
if p.shape != (len(rows),) or any(len(row) != len(RAW_COLUMNS) + 2 for row in rows):
    raise SystemExit("Benchmark rows do not match the NSL schema or cached scores")
yes, no = np.flatnonzero(p >= gate)[:2], np.flatnonzero(p < gate)[:2]
if len(yes) != 2 or len(no) != 2:
    raise SystemExit("Not enough rows to demonstrate both paths")
for name, ids in (("mixed", sorted([*yes, *no])), ("clear", no)):
    with (root / f"{name}.csv").open("x", encoding="utf-8", newline="") as dst:
        writer = csv.writer(dst)
        writer.writerow(RAW_COLUMNS)
        writer.writerows(rows[i][:-2] for i in ids)
PYCODE

for case in mixed clear; do
  python Framework/nsl_core.py detect-and-explain \
    --bundle "$RUN/bundle" --input-csv "$RUN/$case.csv" \
    --out-json "$RUN/$case.json" --out-html "$RUN/$case.html" --max-explained 2
done
```

## Trình bày và kiểm kết quả kỳ vọng

1. **Giới thiệu đầu vào.** Cho xem header 41 đặc trưng, không có label,
   gói train có schema, SHA-256 và ngưỡng. Không chiếu dữ liệu nhạy cảm;
   chỉ dùng CSV benchmark của bước chuẩn bị.
2. **Mở `mixed.html`.** Kỳ vọng 4 dòng, 2 cảnh báo, 2 không cảnh báo, 2
   giải thích. Chọn một cảnh báo: so điểm Attack với ngưỡng, đọc lớp
   TabNet rồi lần lượt xem TreeSHAP (raw margin có dấu), mask (trọng số chọn
   đặc trưng, không dấu) và LIME (xấp xỉ cục bộ cho lớp dự đoán).
3. **Chạy `clear`.** Kỳ vọng 2 dòng, 0 cảnh báo, 0 giải thích và
   `stage2_ms=0`; không có fingerprint Stage 2 trong JSON. Không minh họa
   như mọi dòng không qua gate chắc chắn là benign.
4. **Mở `bundle/evaluation.json`.** Đây mới là đánh giá toàn bộ 22.544
   dòng test. Nói rõ FPR validation 0,995%, test 8,44%; FNR test 17,62%.
   Không dùng hai cảnh báo demo để tuyên bố độ chính xác hoặc chất lượng XAI,
   không dùng SHAP/LIME làm bằng chứng nguyên nhân.
5. **Lưu bằng chứng tối thiểu.** Commit, lệnh, seed, phiên bản CPU/runtime,
   hash tệp, đếm cảnh báo/bypass và bảng metric đủ mẫu số. Không commit
   checkpoint, file demo từng dòng hay thông tin nhạy cảm.

**Diễn tập đã kiểm:** bundle train lại từ nguồn trên CPU, `mixed` đúng
2/4 cảnh báo và có đủ 2 giải thích; `clear` đúng 0/2 và không tải Stage 2.
Không công bố dữ liệu từng dòng.
