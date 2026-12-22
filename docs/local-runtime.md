# Chạy XAI-IDS trên máy local

Kiểm tra runtime cuối **21/12/2026** ghi macOS 26.7.3, Intel Core i5-1038NG7 (4 lõi/8 luồng), RAM 16 GiB, Intel Iris Plus Graphics (Metal 3, không CUDA), còn **58 GiB/466 GiB**. Docker daemon chạy Linux amd64 với 2 CPU/8,41 GiB; wrapper giới hạn job ở 2 CPU/7 GiB. Image `xai-ids:packet` là `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`; trong image có Python 3.12.16 và PyTorch `2.14.1+cpu`, `torch.cuda.is_available() == False`. Host Python 3.9.6 không dùng cho nghiên cứu; các lệnh chạy trong Docker. Lần kiểm này không đo lại kích thước `.local/data` và `.local/runs`. [Receipt runtime cuối](results/local-runtime-recheck-final-20261221.md); [receipt Colab riêng](results/colab-status-audit-20261221-reauth.json).

Kiểm tra sau khi đổi tài khoản lúc 10:33 ICT ngày 21/12: Colab CLI xác thực thành công, còn 245,35 CU, usage 0 CU/giờ và không có assignment. Không tạo GPU mới vì ma trận E1–E6 và transfer bổ sung đã có receipt, còn việc mở holdout xác nhận cần dữ liệu/provenance phù hợp chứ không cần thêm compute. [Receipt read-only](results/colab-status-audit-20261221-reauth.json). Receipt 254,14 CU trước đó được giữ làm snapshot lịch sử.

Snapshot ngày 20/12: Docker có các image nghiên cứu `core`, `benchmark`,
`packet` và `cyberflow-cfm`; Colab CLI khi đó báo balance 464,32 CU. Audit
read-only cùng ngày xác nhận PID XAI-IDS `run_study` đã kết thúc, log cuối ghi
3 lệnh/56 report được reuse; đồng thời thấy process Python khác trên
assignment. Vì vậy không xem tài nguyên này là trống và không dừng process đó.
Xem [receipt trạng thái Colab ngày 20/12](results/colab-status-audit-20261220.json).

Kiểm tra lại ngày **17/12/2026**: macOS 26.7.3 (build 25G342, Darwin kernel 25.6.0), MacBookPro16,2, Intel Core i5-1038NG7 4 lõi vật lý/8 luồng, RAM 16 GiB, Intel Iris Plus Graphics (Metal 3, không có CUDA), còn **127 GiB** trên volume dữ liệu APFS lúc kiểm tra. Docker context `kiri` (Docker 27.5.1) chạy Linux x86_64 với 2 vCPU và 8.41 GiB RAM khả dụng; wrapper giới hạn từng job ở 2 CPU và 7 GiB. Container nghiên cứu dùng Python 3.12.16, PyTorch CPU 2.14.1, NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.5.2 và LightGBM 4.7.0. Python có sẵn trên macOS là 3.9.6, không dùng làm môi trường chạy nghiên cứu. Bản PyTorch đã ghim thiếu wheel native cho macOS Intel.

Kiểm tra runtime ngày 17/12/2026: container Python **3.12.16**, PyTorch `2.14.1+cpu`, `torch.cuda.is_available() == False`; GPU Intel Iris Plus không dùng CUDA. Số dung lượng trống thay đổi theo mức sử dụng; mốc 158 GiB ngày 16/12 và 190 GiB ngày 13/12 là các lần đo lịch sử.

Kiểm tra lại ngày 18/12/2026: máy Darwin x86_64 có 4 core vật lý/8 luồng, 16 GiB RAM, volume 466 GiB với 115 GiB trống; Docker host báo 8.41 GiB RAM khả dụng, container test giới hạn 2 vCPU/7 GiB. Python host vẫn 3.9.6; nghiên cứu chạy trong Docker. Suite ngày 18/12 bằng image `packet` đạt **387 passed, 0 skipped, 4 warnings trong 63,48 giây** ([receipt](results/test-suite-20261218-simargl2022-core.md)); full suite sau Core CLI audits ngày 19/12 đạt **409 passed, 0 skipped, 5 warnings trong 54,12 giây** ([receipt lịch sử](results/test-suite-20261219-core-cli-audit.md)); gồm selector/parser PCAP IoT-23, kiểm PCAP, manifest guard và regression cho thứ tự E6 report. [Audit report](results/report-ordering-audit-20261218.md) ghi so sánh lại 21 CSV, 11 PNG và 1 SVG. Image này kế thừa Core và cài Scapy ghim 2.8.0; build hoàn tất `pip check`. Các suite tại `8a77ceb`, Core-only `d83d4cc` (355 passed, 1 skipped) và grouped E5/E6 được giữ làm lịch sử ([scenario holdout](results/test-suite-20261218-scenario-holdout.md), [Core-only](results/test-suite-20261218-knn-supplement.md), [grouped E5/E6](results/test-suite-20261218-grouped-e5e6.md)).

Mốc runtime ngày 20/12/2026 ghi nhận còn **70 GiB**; lần recheck cuối 21/12 ghi **58 GiB** trên volume dữ liệu 466 GiB ([receipt](results/local-runtime-recheck-final-20261221.md)). Các số 63/60 GiB là snapshot trước đó. Host Python 3.9.6 không dùng làm môi trường nghiên cứu; container suite chạy Python 3.12 trên Docker, giới hạn 2 vCPU/7 GiB. Máy không có GPU NVIDIA/CUDA; dùng Colab cho các lượt đã ghi receipt GPU, còn kiểm tra hiện tại chạy CPU trong Docker local. Source snapshot `d1675f6` đã được giải nén và kiểm đúng archive: full suite **472 passed, 1 skipped, 19 warnings trong 70,56 giây**; package-focused suite **4/4 trong 5,36 giây**. Skip duy nhất cần prepared SIMARGL local-only. Checkout code `be8f26b` có artifact này và đạt **473 passed, 0 skipped, 19 warnings trong 76,87 giây** ([receipt archive](results/test-suite-final-source-archive-20261221.md), [receipt checkout](results/test-suite-local-checkout-final-20261221.md)). Receipt package 4/4 trên `0c62071` được giữ lịch sử tại [file riêng](results/test-suite-package-20261220-0c62071.md).

Lần đo trước ngày **19/12/2026** sau audit bàn giao: macOS 26.7.3, Darwin x86_64, Intel Core i5-1038NG7, 8 logical CPU, RAM 16 GiB, còn **87 GiB** trên volume 466 GiB; Docker context `kiri`, daemon khi đó báo 2 CPU/8.41 GiB; Python host 3.9.6 và không có CUDA. Đây là snapshot lịch sử, không phải số dung lượng hiện tại.

Đo lại **20/12/2026**: MacBookPro16,2, macOS 26.7.3, Darwin x86_64, Intel Core i5-1038NG7, 8 logical CPU, RAM 16 GiB, đồ họa tích hợp Intel Iris Plus (Metal 3, không có CUDA). Volume dữ liệu 466 GiB còn **70 GiB** (**85% đã dùng**); `.local/data` chiếm khoảng 41 GiB theo lần audit trước. Python host vẫn là 3.9.6 và không dùng cho nghiên cứu. Docker CLI 29.9.2, context `kiri`, daemon x86_64 với 2 CPU/8.41 GiB; runner tiếp tục giới hạn tác vụ nghiên cứu ở 2 CPU/7 GiB. Các image `core`, `benchmark`, `packet`, `cfm-e6`, `cicids-day` hiện có local; không cần tải lại khi dùng đúng tag. Full packet suite sau tích hợp Core TabNet epoch resume được ghi ở [receipt hiện hành](results/test-suite-20261220-e5-five-seed-runner.md).

Image `core` dùng cho test, hai CLI Core và các phép đo XAI. Image `benchmark` bổ sung TensorFlow CPU 2.16.2 cho MLP và DNN của E1. Image chứa dependency, còn mã nguồn được gắn vào lúc chạy. Các phiên bản trực tiếp của Core được ghim, các phụ thuộc gián tiếp được giải tại lúc build. Có thể lưu `pip freeze` và image ID cùng manifest của một lượt nghiên cứu.

Profile `cicids-day` được thêm để tiếp tục capture-day E1 theo manifest cũ: Python 3.12.16, package lock đầy đủ, TensorFlow 2.21.0, Linux amd64, CPU-only. Dựng bằng `scripts/local.sh build cicids-day`; lockfile loại riêng PyTorch vì Dockerfile cài wheel CPU từ index chính thức. Run dùng 2 vCPU/7 GiB, cùng source checkout read-only và `/data` read-only. Manifest lịch sử không lưu Python/OS/accelerator, vì vậy package-key parity không khẳng định bitwise runtime parity.

```sh
scripts/local.sh build core
scripts/local.sh run python -m pip check
scripts/local.sh run python -m pytest -q -p no:cacheprovider

# Full suite including optional PCAP packetization tests
scripts/local.sh build packet
XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider

# Chỉ cần cho E1 có MLP hoặc DNN
scripts/local.sh build benchmark
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python Framework/e1_matrix.py --help

# Chỉ để resume CICIDS capture-day manifest cũ
scripts/local.sh build cicids-day
XAI_IMAGE=xai-ids:cicids-day scripts/local.sh run python -c 'from importlib.metadata import version; print({n: version(n) for n in ("numpy", "pandas", "scikit-learn", "lightgbm", "tensorflow")})'
```

| Đường dẫn trong container | Thư mục trên máy | Quyền trong container |
|---|---|---|
| `/workspace` | Checkout repo | Chỉ đọc |
| `/data` | `.local/data` hoặc `XAI_DATA_DIR` | Chỉ đọc |
| `/work` | `.local/runs` hoặc `XAI_WORK_DIR` | Ghi kết quả và cache của thực nghiệm |

`.local/` được Git bỏ qua. Container dùng UID/GID của người chạy và tắt mạng khi test hoặc chạy nghiên cứu. Wrapper mặc định 2 CPU và 7 GiB bộ nhớ. Có thể chỉnh `XAI_THREADS` và `XAI_MEMORY` theo tài nguyên Docker. Nếu gọi CLI với `--threads`, đặt giá trị tương ứng với wrapper. Trên Kiri hiện tại, chạy một job train tại một thời điểm và dùng `--workers 1 --threads-per-worker 2` khi phải chạy mới E2. Giữ batch size và ngân sách cập nhật đã định nghĩa trong protocol.

## Detect trước, giải thích nền

Với Core `detect-and-explain`, `--async-xai` chạy phần giải thích trong container nền và trả quyền điều khiển sau khi file quyết định được ghi. Lệnh cần cả `--detections-json` và `--job-status-json`, với các output mới nằm dưới `/work`. JSON trạng thái ghi fingerprint bundle/input, container, thời điểm phát hiện, hash output và trạng thái cuối. Theo dõi hoặc dừng job bằng:

```sh
scripts/local.sh xai-status /work/my-run/job.json
scripts/local.sh xai-stop /work/my-run/job.json
```

`xai-status` tự đánh dấu `interrupted` nếu worker đã thoát mà receipt chưa có trạng thái kết thúc. `xai-stop` yêu cầu hủy container còn chạy. Lệnh detect đồng bộ vẫn dùng được như trước.

## Kiểm nguồn và chạy demo NSL-KDD

Trang UNB xác định hai file tập đầy đủ và ghi rằng nguồn tải trực tiếp đã dừng. Script dùng bản mirror ghim theo commit, ưu tiên file gốc đã có và xác minh SHA-256 của cả hai file theo lượt CPU trước. Script kiểm thêm 125.973 dòng train, 22.544 dòng test và 43 trường mỗi dòng. Chạy lại lệnh sẽ xác minh file đang có. [Mirror ghim](https://github.com/defcom17/NSL_KDD/tree/27bbbdf5c5cccf9970b8b6037a0f19dc09c5a0a9) · [SHA-256 lượt trước](results/core-nsl-hosted-cpu.md)

Trích dẫn dữ liệu ISCX NSL-KDD, University of New Brunswick (2009) và M. Tavallaee, E. Bagheri, W. Lu, A. Ghorbani, *A Detailed Analysis of the KDD CUP 99 Data Set*, CISDA 2009. [Trang dữ liệu UNB](https://www.unb.ca/cic/datasets/nsl.html)

```sh
python3 scripts/acquire_nsl.py
scripts/local.sh run python Framework/nsl_core.py train \
  --train-file '/data/nsl-kdd/KDDTrain+.txt' \
  --test-file '/data/nsl-kdd/KDDTest+.txt' \
  --out /work/nsl-seed42 --seed 42 --threads 2

scripts/local.sh run python scripts/nsl_demo.py \
  --bundle /work/nsl-seed42 --test-file '/data/nsl-kdd/KDDTest+.txt' \
  --out /work/nsl-seed42-demo --threads 2
```

Lệnh demo đối chiếu hash file test và bundle, lấy hai dòng thật qua cổng và hai dòng dưới ngưỡng từ điểm đã lưu, rồi bỏ nhãn/difficulty trước inference. Nó xác minh ca `mixed` có 4 dòng, 2 cảnh báo và 2 giải thích, và ca `clear` có 2 dòng, 0 cảnh báo và 0 lượt gọi tầng 2. Bộ mẫu cố ý cân bằng hai nhánh; chỉ dùng để kiểm chức năng. Nếu đã có bundle hợp lệ, chạy lệnh demo trực tiếp với đường dẫn bundle đó. Dùng thư mục demo mới để giữ bản kết quả trước.

CICIDS-2017 dùng `python3 scripts/acquire_cicids.py` để kiểm bản archive ghim và chuẩn bị tám CSV. Nếu đã có archive, truyền `--archive /path/to/archive.zip`. CLI train trong cùng image Core nhận `--raw-dir /data/cicids-2017`. Lệnh infer và schema ở [runbook CICIDS](core-cicids-reproduce.md).

## Giữ kết quả giữa các đợt chạy

- Lưu `bundle.json`, `evaluation.json`, log, checksum đầu vào, commit, image ID và `pip freeze` cùng kết quả. Bundle chỉ load được từ các artifact còn khớp manifest; giữ cả thư mục khi di chuyển bundle tin cậy sang thư mục mới.
- E1 dùng lại kết quả hoàn tất theo model/seed khi manifest khớp. E2 dùng lại lượt có receipt hợp lệ; `--retry-incomplete` lưu log/output dở vào `<model>/.incomplete/` nhưng giữ checkpoint TabNet theo epoch để tiếp tục đúng seed. Checkpoint ràng buộc dữ liệu sau resampling, recipe, mã nguồn và phiên bản runtime; nếu không khớp, runner dừng. Các job khác đã có receipt vẫn được giữ và tái sử dụng. E5 dùng checkpoint theo shard. Đọc chính sách phục hồi của runner trước khi nối một output cũ. [Danh tính E1/E2](e1-e2-run-identity.md) · [Ngân sách và resume E2](e2-matched-budget.md) · [E5 đầy đủ trên NSL](e5-nsl-full.md)
- Core CLI `train --resume` xác minh `core-run.json` (hash nguồn, cấu hình, mã nguồn, package, OS và kiến trúc) rồi tái dùng completed stages chỉ khi output và receipt khớp. Với Stage 2, checkpoint TabNet theo epoch được giữ lại chỉ khi checkpoint tree có receipt/tensor và không chứa symlink/hardlink; `launch_run` tiếp tục dưới exclusive E2 launcher lock. `TabNetModel` kiểm tra checksum cùng dữ liệu/seed/recipe/runtime trước khi khôi phục optimizer và RNG. Stage chưa có checkpoint an toàn, sai identity, thiếu receipt hoặc output bất thường đi vào `.recovery` rồi chạy lại hoặc dừng fail-closed. Unit/integration tests xác nhận stage giữ checkpoint qua nhánh Core→E2, parity sau epoch interruption, và từ chối dữ liệu/recipe khác. Không dùng test để chọn lại threshold/model.
- Dùng duy nhất một launcher trên cùng thư mục thực nghiệm. Chỉ chạy lại hàng cần bằng chứng mới. Các kết quả lịch sử đã công bố vẫn ở `docs/results/`, còn dữ liệu thô, checkpoint, điểm từng dòng và mẫu demo lưu local.

Ví dụ lệnh E1 cho một split NSL đã chuẩn bị, khi cần một lần đánh giá mới theo recipe full dữ liệu. `--out` là đường dẫn riêng của ma trận.

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python Framework/e1_matrix.py \
  --nsl-kdd /work/nsl-seed42/prepared --out /work/e1-nsl-local \
  --max-fpr 0.01 --max-epochs 30 --patience 5
```

## Chạy các giai đoạn E1–E6 theo thứ tự

`scripts/run_study.py` gọi các runner hiện có tuần tự và mặc định dùng seed 42–46 cho các ma trận. E1 có thể nhận riêng một hoặc nhiều split đã chuẩn bị; dùng `--simargl2021` khi chủ động cung cấp split SIMARGL theo protocol đã duyệt. E2–E4 chỉ áp dụng NSL/CICIDS. Với SIMARGL, chuỗi này đưa cùng split public-LABEL vào E1, E5 TreeSHAP/LIME và E6 Stage 1 sau E1; E6 kiểm receipt E1, tái dựng mô hình trong tiến trình cô lập và chỉ dùng lại refit seed khi manifest, input hash và receipt khớp. Có thể lập/chạy riêng `--stages e6 --simargl2021 ...` nếu đã có E1 receipts; nhánh SIMARGL Stage 1 này không cần manifest E2. Seed dang dở được giữ trong `.recovery` rồi chạy lại; khác run identity cần output path mới. E5 dùng checkpoint theo shard. SIMARGL không được đưa vào E2/E3 hoặc E6 Stage 2.

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python scripts/run_study.py \
  --nsl-kdd /work/nsl-seed42/prepared --cicids-2017 /work/cic-seed42/prepared \
  --nsl-bundle /work/nsl-seed42 --nsl-test '/data/nsl-kdd/KDDTest+.txt' \
  --cic-bundle /work/cic-seed42 --cic-raw /data/cicids-2017 \
  --core-bundles-root /work \
  --work /work/study-local --plan-only
```

`--plan-only` in các lệnh mà không chạy hay ghi file. `--core-bundles-root /work` thêm cả Stage 1 E6 (LIME/TreeSHAP trên neighbor thật) lẫn Stage 2 E6; nếu bỏ cờ này, runner chỉ lập Stage 2 E6 như trước. Khi cần thực nghiệm mới, bỏ cờ đó và chọn hạng mục thiếu bằng `--stages e4 e6` hoặc danh sách tương ứng. Với các lượt E2/E3 từng chạy, truyền `--e2-root` và `--e3-root` trỏ tới artifact thực tế. Các runner tiếp nhận chỉ đọc các checkpoint đủ bằng chứng theo hợp đồng của mình. Mỗi JSON báo cáo có sidecar `.receipt.json`, xác minh argv, Python/OS/ABI, danh sách distribution và phiên bản, hash mã runner/source, fingerprint dữ liệu/model đầu vào và hash nội dung báo cáo. Runner chỉ tái sử dụng báo cáo khi tất cả đều khớp; JSON hoặc receipt cũ, thiếu, bị sửa sẽ được chuyển nguyên vẹn vào `.recovery/` rồi chạy lại. Chỉ các job có report JSON mới được nhận receipt này; E1/E2 và bước chuẩn bị E3 vẫn theo hợp đồng riêng của runner. Muốn tính mới các JSON, đặt `--work` mới và trỏ về artifact train đã xác minh.

### Báo cáo tự động

Mặc định, bước cuối của `run_study.py` là `report`. Bước này kiểm hash từng artifact E2 và receipt của các báo cáo E3–E6, yêu cầu đủ năm seed, rồi ghi bảng CSV, biểu đồ PNG, `report.md` và `manifest.json` vào `WORK/report/`. File thiếu, bị sửa, không có receipt, hoặc các giai đoạn E2, E3, E4, E6 phủ khác bộ dữ liệu làm bước này dừng và không ghi gì. Báo cáo ghi rõ bộ dữ liệu đã phủ ở từng giai đoạn. Khi chọn giai đoạn bằng `--stages`, thêm `report` vào cuối danh sách nếu cần báo cáo cho các giai đoạn đó. Để dựng báo cáo từ một thư mục đã chạy xong:

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python Framework/study_report.py \
  --work /work/study-local --out /work/study-local/report/manifest.json
```

Thêm `--e2-root` nếu E2 nằm ngoài thư mục đó. E1 phải có đủ bảy mô hình và JSON của từng seed; các file này được ghi hash, không có receipt theo từng báo cáo như E3–E6.

`run_study.py` truyền `--expect GIAI_ĐOẠN=BỘ[,BỘ]` cho từng giai đoạn, nên báo cáo dừng khi thiếu một bộ dữ liệu mà lệnh phải tạo ra, kể cả E1, E5 và hai phần của E6. Khi chạy `study_report.py` riêng, lệnh so các giai đoạn với nhau; `--allow-partial` cho phép xuất báo cáo thiếu, có dòng "Incomplete study" ở đầu. Nếu E2 dùng cấu hình đã tuning, báo cáo ghi rõ bộ nào dùng cấu hình đó.

### Lưu đầy đủ lời giải thích của census E5

`run_study.py` chạy E5 NSL/CICIDS với `--save-alerts`. Mỗi shard có thêm `alerts-<dòng đầu>.jsonl.gz`, mỗi dòng là một cảnh báo với TreeSHAP, LIME Stage 1, xác suất Stage 2, masks, LIME Stage 2 và ghi chú cho analyst. Hash của file nằm trong checkpoint của shard, và `study_report.py` kiểm lại hash cùng số cảnh báo. Không có tùy chọn này, census chỉ lưu số tổng hợp như trước.

Runner cũng kiểm symlink và hard link trong mọi input trước lệnh đầu tiên. Nếu bị từ chối, hãy dùng bản sao thật (`cp -R`).

### Báo cáo từ kết quả đã công bố

Để kiểm tra và xuất bảng/biểu đồ từ kết quả tổng hợp đã công bố trong `docs/results/`, chạy `scripts/local.sh run python Framework/report_research.py --out /work/published-audit`. Lệnh kiểm matrix E1 (105 run/3 nguồn), E2–E4, đối chiếu support/confusion, E5 Stage 1/2, E6 Stage 2 và receipt chuyển nguồn CICIDS2017-improved → CICIDS2018-improved. Stage 1 LIME được kiểm manifest, coverage theo lớp, ngưỡng validation, metric test, latency, additivity và aggregate qua năm seed; receipt chuyển nguồn kiểm đủ 10 ngày, CRC, support và micro rates. Báo cáo xuất CSV per-seed/per-class, bảng và biểu đồ FPR/FNR theo ngày cho phép transfer, cùng biểu đồ R²/latency E5 Stage 1 LIME. CyberFlowIoT-GICAP exploratory transfer được xử lý riêng bởi `scripts/audit_cyberflow_cfm_join.py` và `scripts/score_cyberflow_stage1_transfer.py`; MedBIoT Mirai lock có runner preflight/score riêng vì nhãn gắn ở mức capture và không được gộp vào report matrix. Xem các protocol/report cùng receipts `docs/results/e6-cyberflow-*.json` và `docs/results/e6-medbiot-mirai-lock-*.json`. Suite ngày 18/12 đạt **387 passed, 0 skipped, 4 warnings trong 63,48 giây** ([receipt](results/test-suite-20261218-simargl2022-core.md)); full suite sau Core CLI audits ngày 19/12 đạt **409 passed, 0 skipped, 5 warnings trong 54,12 giây** ([receipt lịch sử](results/test-suite-20261219-core-cli-audit.md)); full packet suite ngày 20/12 đạt **461 passed, 0 skipped, 19 warnings trong 67,12 giây** ([receipt lịch sử](results/test-suite-20261220-e5-five-seed-runner.md)); full packet suite trên code commit `04fb483` đạt **473 passed, 0 skipped, 19 warnings trong 78,18 giây**; lượt recheck full checkout đạt **473 passed, 0 skipped, 19 warnings trong 102,67 giây**; source snapshot `c8b5e1d` đạt **472 passed, 1 skipped, 19 warnings** sau giải nén, skip cần artifact SIMARGL local-only. Source ZIP hiện hành có docs-only follow-ups và package suite đạt **4/4** trên archive ([receipt local](results/test-suite-20261221-current-head.md), [receipt source snapshot](results/test-suite-source-archive-20261221.md), [package receipt](results/test-suite-package-20261221-ptit-handoff.md)); image `packet` được dựng từ `requirements-e6-packet.txt` và `pip check` sạch. Để thêm E6 Stage 1 trên cả ba nguồn, truyền `--e6-stage1-nsl /workspace/docs/results/e6-stage1-real-neighbors-nsl.json --e6-stage1-cicids /workspace/docs/results/e6-stage1-real-neighbors-cicids.json --e6-stage1-simargl /workspace/docs/results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json`. Verifier so fingerprint, coverage, support, E1 manifest chính và model-refit parity; lượt kiểm ngày 18/12/2026 đã xuất **21 CSV, 11 PNG và 1 SVG** tại `.local/runs/published-e6-simargl-grouped-20261218-v8/`, gồm E6 Stage 1 cho cả NSL, CICIDS và SIMARGL grouped-vector. Receipt SIMARGL pre-grouped bị từ chối vì E1 manifest không khớp. Gói aggregate lịch sử nằm tại `.local/runs/final-delivery-20261220/xai-ids-research-results-2026-12-20.zip` (824 thành viên, 823 SHA-256 manifest entries; checksum ZIP trong sidecar). Gói bàn giao hiện hành nằm tại `.local/runs/final-delivery-colab-20261221/` và gồm source ZIP, Colab replay archive 2.465 file, report cùng manifest/checksum; không có raw PCAP; Colab archive gồm model/checkpoint và prediction arrays theo mẫu để tái lập. Source ZIP không chứa dataset/output. Thư mục output nằm ở `.local/runs/` và không commit dữ liệu từng dòng. Tùy chọn chạy Stage 2 với TabNet CUDA trên Google Colab, gồm workflow tạo runtime, kiểm receipt và thu hồi kết quả, nằm trong [runbook Colab GPU](colab-gpu.md).

### IoMT-TrafficData extraction gate

The latest post-hoc exploratory procedure is
[`iomt-trafficdata-transfer-protocol-v3.md`](iomt-trafficdata-transfer-protocol-v3.md).
The run converted ten pinned source captures to raw-IP PCAP and completed CFM
4.0 extraction on a dedicated Colab high-RAM runtime. The score-blind receipt
is `docs/results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json`; it
fails on five `Protocol=0` rows in Net Scan. A follow-up audit found no
IP protocol-zero field in 3,287,764 packets in the pinned raw-IP PCAP, so the
source mismatch remains unresolved. The scorer has not loaded the CICIDS source
models and no target metrics exist; see the [mismatch report and receipt](results/iomt-trafficdata-protocol-zero-mismatch-20261219.md). The audit accounts
for CFM's completion log count including the CSV header. Reproduce the audit
with `scripts/local.sh run python scripts/audit_iomt_cfm_output_v3.py` and the
paths in the v3 protocol. Raw PCAPs, converted captures, flow CSVs, receipts,
and extraction logs stay under `.local/data/` and are excluded from delivery.

### Đóng gói kết quả để bàn giao

Từ gốc repo, truyền commit có đúng phiên bản `Framework/report_research.py` đã sinh bảng/hình. Script đóng gói đối chiếu source hiện tại với file trong commit và từ chối commit cũ hoặc không khớp. Ví dụ cho bộ aggregate đã kiểm ở đây:

```sh
python3 scripts/package_research_results.py \
  --aggregate-dir .local/runs/published-audit-20261219-metadata-corrected-final \
  --out-dir .local/runs/final-delivery-comprehensive-audit-20261219 \
  --report-source-commit "$(git log -1 --format=%H -- Framework/report_research.py)"
```

Script đóng kèm báo cáo FlowLint/sensitivity CICIDS, audit/receipts IoT-23, báo cáo, JSON và mã nguồn GeNIS transfer/shift, CyberFlow external exploratory report/join/score receipts và code (không gồm raw PCAP hoặc mapped row-level CSV), suite receipt mới nhất, hướng dẫn E2 resume, mã nguồn/checkpoint TabNet theo epoch và test parity, CICIDS capture-day audit **140/140** cùng 140 run receipts (và giữ snapshot partial 58/140 như lịch sử), lockfile runtime capture-day, [SIMARGL2021 grouped-vector E1](simargl-public-grouped-vector.md) với receipts E5/E6, và phép SIMARGL2021→2022 post-hoc riêng với protocol, report, aggregate receipt và runner hash. CyberFlow second-session follow-up được kèm protocol đã khóa, report và join/score receipts aggregate-only. Script kiểm số lượng aggregate **21 CSV, 11 PNG, 1 SVG**, xác minh CRC cùng SHA-256 cho từng thành viên, rồi ghi ZIP và checksum. Gói không gồm dữ liệu raw, checkpoint, model bundle hay output theo từng flow. Checksum ZIP được ghi ở file `.zip.sha256` bên cạnh archive. Cùng input và source commit tạo ZIP có hash ổn định. Nếu aggregate được sinh bởi commit khác, hãy truyền đúng commit đó.
