# Chạy lại demo NSL-KDD từ dữ liệu gốc

CLI này là đường chạy offline trên CPU cho một cấu hình: LightGBM nhị phân
→ TabNet attack-only kèm k-Means SMOTE → TreeSHAP/TabNet Masks/LIME. Không cần
checkpoint cũ, không cần chạy ma trận E2/E3, và không cần CICIDS/SIMARGL.
Đầu vào là các file benchmark cục bộ, không phải PCAP hay nguồn mạng live.

## 1. Chuẩn bị

Dùng Python 3.12 trên Linux và hai file gốc `KDDTrain+.txt`, `KDDTest+.txt`.
Cài PyTorch CPU trước rồi cài phụ thuộc CLI; không cần TensorFlow hay GPU.

```sh
python3.12 -m venv .venv-core
. .venv-core/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
python -m pip install -r requirements-core.txt
```

`requirements-core.txt` ghi các phiên bản thư viện trực tiếp của môi trường
kiểm chứng; không phải lockfile đầy đủ cho mọi nền tảng.

## 2. Train từ đầu và đánh giá

```sh
python Framework/nsl_core.py train \
  --train-file /path/to/KDDTrain+.txt \
  --test-file /path/to/KDDTest+.txt \
  --out ./nsl-bundle --seed 42 --threads 2
```

`--out` phải chưa tồn tại hoặc là thư mục rỗng cho lượt mới. Nếu bị gián
đoạn, giữ thư mục đó và chạy lại cùng lệnh với `--resume`; chỉ stage đã xong
và qua kiểm hash/receipt mới được tái sử dụng. Stage 2 TabNet giữ checkpoint
epoch khi inventory an toàn và tiếp tục sau khi kiểm lại identity của dữ
liệu sau resampling, recipe, seed, runtime và source. Checkpoint thiếu/hỏng/
không khớp được lưu trong `.recovery/` rồi Stage 2 chạy lại từ đầu; các stage
khác chỉ resume ở ranh giới stage. Dùng KDDTrain+ để
chia train/validation (seed 42, tỷ lệ validation 0,1); scaler/one-hot fit
chỉ trên train. Không oversample ở bước chuẩn bị. TabNet cân bằng **chỉ**
các dòng attack trong train; dùng cùng quy hoạch ngân sách E2 (trần 1.600
bước, đánh giá attack-only ở bước này). LightGBM chọn ngưỡng với ngân sách
FPR validation 1%. `evaluation.json` đánh giá **hai giai đoạn** với ngưỡng
đóng băng trên KDDTest+; không dùng test để chọn threshold hay trọng số.

`bundle.json` là dấu hoàn tất và ghi hash, seed, phiên bản runtime, và ngân
sách train. Giữ **cả thư mục**: ngoài checkpoint còn có split artifact kiểm
chứng và dữ liệu nền train cho LIME. Mục tiêu là tự chạy lại từ nguồn, chưa
phải gói production gọn để phân phối. Hash phát hiện file khác với manifest,
không chứng thực checkpoint từ người khác. Chỉ tải bundle do mình tạo/tin cậy,
không đăng dữ liệu hay checkpoint lên GitHub.

## 3. Detect và giải thích

Nếu chưa có file CSV thô riêng, tạo nhanh một CSV demo từ tối đa 64 dòng
đầu của benchmark test, chỉ để kiểm tra pipeline (không suy ra chất lượng
mô hình từ mẫu này):

```sh
python - /path/to/KDDTest+.txt ./raw-features.csv <<'PYCODE'
import csv
import sys
from itertools import islice
from pathlib import Path

sys.path.insert(0, str(Path("Framework").resolve()))
from nsl_csv_transform import RAW_COLUMNS

with open(sys.argv[1], encoding="utf-8", newline="") as src, \
     open(sys.argv[2], "x", encoding="utf-8", newline="") as dst:
    out = csv.writer(dst)
    out.writerow(RAW_COLUMNS)
    for row in islice(csv.reader(src), 64):
        if len(row) != len(RAW_COLUMNS) + 2:
            raise ValueError("Expected an original NSL-KDD row")
        out.writerow(row[:-2])
PYCODE
```

```sh
python Framework/nsl_core.py detect-and-explain \
  --bundle ./nsl-bundle --input-csv ./raw-features.csv \
  --out-json ./demo/alerts.json --out-html ./demo/alerts.html
```

CSV cần 41 cột đặc trưng có tên, không nhãn và không difficulty. Xem
[schema](../Framework/NSL_preprossing.py) và [kiểm chứng CSV thô](core-nsl-raw-csv.md).
Thêm `--use-alert-id` nếu có cột `alert_id` duy nhất. CLI chấm toàn bộ
các dòng, mặc định giải thích tối đa 20 cảnh báo theo thứ tự CSV (điều
chỉnh bằng `--max-explained`). Nhánh không có cảnh báo không khởi tạo TabNet.
Đặt hai file báo cáo ngoài thư mục bundle.

## Kết quả kiểm chứng lại từ đầu

- Linux, Python 3.12.16, PyTorch CPU, 2 luồng, model seed 42. Tạo bundle từ
  hai file gốc trong thư mục trống, không đọc checkpoint cũ. Toàn bộ lượt
  train và đánh giá mất khoảng 75 giây trên máy kiểm chứng. Stage 2 chạy 9 epoch
  (ước tính 1.449 bước tối ưu). Điểm validation/test Stage 1 khớp tuyệt đối
  với E3 cùng seed.
- Đánh giá trên **22.544 dòng KDDTest+**: Stage 1 FPR validation **0,995%**,
  FPR test **8,44%**, FNR test **17,62%**; macro-F1 hai giai đoạn **0,6237**.
  Chạy lại được không đồng nghĩa đạt ngân sách FPR trên dữ liệu khác phân phối.
- Chuyển riêng 19 file được liệt kê cùng `bundle.json` sang thư mục mới và
  chạy CLI: 4/4 cảnh báo mẫu có JSON/HTML; file 3 dòng không cảnh báo
  không tải checkpoint TabNet vào bộ nhớ. **99 tests pass**.

## Rerun clean-room bàn giao ngày 17/12/2026

Sau checklist tiếp nhận, train seed 42 thêm một lần từ `KDDTrain+`/
`KDDTest+` trong thư mục bundle mới bằng `scripts/local.sh`, image
`xai-ids:core`, Docker CPU 2 luồng. Tiếp đó `scripts/nsl_demo.py` nạp đúng
bundle và tự dựng CSV minh họa từ score đã lưu, sau khi xác minh hash và số
dòng test. Mixed xuất **4 dòng, 2 alert, 2 explanation**; clear xuất **2
dòng, 0 alert, 0 explanation**, không gọi Stage 2. Receipt có source/code/
runtime/bundle/report hashes và per-class supports tại
[core-nsl-handoff-rerun-20261217.json](results/core-nsl-handoff-rerun-20261217.json).

Run này không đọc checkpoint cũ và không cộng vào E1/E3. Fit time do model
báo là LightGBM **8,26 giây**, TabNet k-Means SMOTE **397,495 giây** với
1.449 updates dự kiến; đây là máy Docker CPU hiện tại, không thay số đo
trên máy kiểm chứng trước đó và không phải latency/SLA. Test vẫn có FPR
**8,444%**, FNR **17,619%**, và hai tầng macro-F1 **0,62549**.

## Kiểm lại CLI từ bundle đã có ngày 19/12/2026

Sau commit `3c5591a`, `scripts/nsl_demo.py` chạy lại từ bundle clean-room
`final-audit-nsl-bundle` và file test khớp SHA-256. Luồng mixed xuất 4 dòng,
2 alert và 2 giải thích JSON/HTML; luồng clear xuất 2 dòng, 0 alert, 0 giải
thích và `stage2_ms=0`. Đây chỉ là kiểm tra đường chạy; hai mẫu được chọn từ
score cache để kích hoạt hai nhánh, không phải metric đánh giá. Receipt tổng
hợp, hash đầu vào/mã và hash báo cáo ở
[core-nsl-cli-post-audit-20261219.json](results/core-nsl-cli-post-audit-20261219.json).

Một bundle local cũ bị verifier từ chối trước khi chấm vì các artifact của
nó là hard link. Lượt kiểm hiện tại dùng bundle độc lập clean-room; không sửa
hay thay thế bundle cũ. Xem receipt để biết đường dẫn và lý do chính xác.

## Train và demo từ source ZIP bàn giao, 20/12/2026

Đã giải nén source ZIP commit `1b63f7f` vào thư mục extraction mới, rồi dùng
`scripts/local.sh` nằm trong chính thư mục đó để tạo bundle seed 42 từ hai
raw file local trong Docker `xai-ids:core` (CPU, 2 luồng). Không đọc bundle
hay checkpoint cũ. `evaluation.json` có 22.544 test rows; threshold 0,004702
được chọn trên validation (FPR 0,995%). Trên test, gate FPR là 8,444%, FNR
17,619%, ROC-AUC 0,9609, AP 0,9660; end-to-end macro-F1 là 0,62549. R2L
recall 32,86% (support 2.885), U2R recall 23,88% (support 67); không gộp
điểm này thành tuyên bố đạt SLA.

Từ bundle vừa train, mixed path cho 4 dòng: 2 alert và 2 explanation;
clear path cho 2 dòng: 0 alert, 0 explanation, `stage2_ms=0`. JSON/HTML
được sinh cho cả hai; mẫu chỉ được chọn để kích hoạt hai nhánh, không dùng
làm metric. Receipt aggregate và hash nằm tại
[core-nsl-source-zip-cleanroom-20261220.json](results/core-nsl-source-zip-cleanroom-20261220.json).

### Xác nhận lại bằng source bàn giao hiện hành

Ngày 20/12/2026, mình giải nén source ZIP ở commit `0b4f412` vào thư mục
source mới, dùng đúng `scripts/local.sh` trong bản giải nén và một thư mục
work mới. Seed 42 train từ hai file NSL-KDD đã kiểm hash, không đọc bundle hay
checkpoint cũ. Docker `xai-ids:core` dùng Python 3.12.16, PyTorch CPU và hai
luồng. Bundle mới có manifest hash cho 33 file; test có 22.544 dòng.

Gate chọn threshold `0,00470169`, FPR validation `0,995%`; trên test FPR là
`8,444%`, FNR `17,619%`, ROC-AUC `0,9609`, AP `0,9660`, end-to-end macro-F1
`0,62549`. R2L recall là `32,86%` (support 2.885), U2R recall `23,88%`
(support 67). Demo từ bundle này trả mixed **4 dòng / 2 alert / 2 explanation**
và clear **2 dòng / 0 alert / 0 explanation**; clear không gọi Stage 2
(`stage2_ms=0`). Receipt hash-bound là
[core-nsl-cleanroom-20261220.json](results/core-nsl-cleanroom-20261220.json).
Đây là xác nhận tái lập của người thực hiện, chưa phải đánh giá độc lập của
bên nghiệm thu và không chứng minh SLA hay hiệu quả trên PCAP/live traffic.

## Source ZIP smoke kiểm lại sau E3, 21/12/2026

Source ZIP commit `bbe4b34` được giải nén riêng và full suite chạy **469/470**;
test SIMARGL bổ sung skip vì prepared artifact đó local-only. Package suite
trong cùng bản giải nén đạt **4/4**. Bundle NSL seed 42 được train từ source
snapshot `a0330bf` ngay trước thay đổi test-only; mọi hash mã train ghi trong
bundle khớp source `bbe4b34`. Từ source `bbe4b34`, CLI lại xuất mixed
**4 dòng / 2 alert / 2 explanation** và clear **2 dòng / 0 alert / 0 Stage 2**.
Metrics không đổi: threshold `0,00470169`, validation FPR `0,995%`, test FPR
`8,444%`, FNR `17,619%`, ROC-AUC `0,9609`, AP `0,9660`, macro-F1 hai tầng
`0,62549`. Receipt hash-bound: [source ZIP smoke](results/core-nsl-source-zip-smoke-20261221.json) và
[hệ test source-only](results/test-suite-source-archive-20261221.md).
Đây là xác nhận CLI của source đã giải nén; các dòng demo chỉ kích hoạt hai
nhánh và không phải phép đánh giá holdout.

## E2E từ source ZIP bàn giao cuối, 22/12/2026

Từ source ZIP commit `ce0ccf7`, `scripts/local.sh` đã gọi `scripts/nsl_demo.py`
với bundle seed-42 clean-room và `KDDTest+.txt` đã kiểm SHA-256. Không train
lại hoặc refit. CLI tạo JSON và HTML cho mixed (4 dòng, 2 alert, 2 explanation)
và clear (2 dòng, không alert, không explanation, Stage 2 không chạy).
Các dòng được chọn từ score cache để kích hoạt hai nhánh, nên đây là kiểm thử
luồng phần mềm, không phải metric đại diện hay lượt E1/E3 mới. Đầu vào là CSV
đặc trưng flow, không phải PCAP/live traffic. Hash source, bundle và output:
[biên nhận E2E source ZIP cuối](results/core-nsl-final-source-zip-e2e-20261222.json).

Kiểm tra lại trên source ZIP commit `3c00c34` cũng chạy đủ ba benchmark chính
NSL-KDD, CICIDS-2017 và SIMARGL2021 public-LABEL; cả ba có mixed 4 dòng/2 alert/
2 explanation và clear 2 dòng/0 alert/0 explanation. Biên nhận chung ràng buộc
hash archive, code, bundle, input và JSON/HTML, tại
[core-three-benchmark E2E receipt](results/core-three-benchmark-final-source-zip-e2e-20261222.json).
Các mẫu chỉ dùng kiểm tra hai nhánh CLI, không phải metric đại diện; SIMARGL
Core chỉ có Stage 1.
