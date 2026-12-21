# Nguồn SIMARGL bàn giao và ứng viên test độc lập

## CUPID human-flow transfer (exploratory; 20/12/2026)

The CUPID project publishes a human-generated labelled CICFlowMeter CSV under
CC BY-SA 4.0 and describes separate benign surfing and DVWA attack captures.
The official human CSV was available in the workspace and passed the frozen
15-feature numeric/schema gate. It contains 247,382 rows, with 191,813 Normal
and 55,569 Attack labels. Its CSV does not retain a capture/session key, and
the exact CICFlowMeter version is not established. Frozen CICIDS E1 Stage 1
transfer therefore remains exploratory and cannot provide capture-independent
confirmation. The initial label/source-IP gate stop and its correction are
recorded in the [preflight receipt](results/cupid-human-preflight-20261220.json);
the [report](cupid-human-stage1-transfer-20261220.md) and [locked
protocol](cupid-human-transfer-protocol-20261220.md) keep it separate from
the SIMARGL2021 `LABEL` denominator.

## Đã xác minh nguồn nào

Ngày 13/12/2026 đã xác định bộ **SIMARGL2022 v1** từ H2020 SIMARGL là
nguồn cung cấp đúng 20 tệp CSV được gọi tên trong script gốc. Ngày
15/12/2026, ma trận riêng **35/35 E1** đã hoàn tất trên holdout theo ngày
capture; xem [kết quả và giới hạn](simargl2022-e1-capture-day.md). Đề cương
ghi **RoEduNet-SIMARGL2021**, còn script dùng các bản ghi thu tháng 3/2022.
Phạm vi chốt ngày 13/12/2026 giữ SIMARGL2021 trong mẫu số E1 và báo
SIMARGL2022 riêng. Ngày 14/12/2026, 35 lượt E1 đã chạy trên archive public
2021 v1 (`LABEL`); xem [bảng kết quả và giới hạn](simargl-public-e1-full.md).
Hai kết quả không đồng nhất và không gộp. [Kiểm chứng nguồn sensor và
giao thức](simargl2022-sensor-source.md).

| Nguồn | Kết quả |
|---|---|
| Snapshot bàn giao trên GitHub và nhánh làm việc | Script gốc ghi đủ tên 7 tệp Normal, 6 DoS, 6 Port Scanning và 1 Malware tùy chọn. Git lưu script và file test NSL. [Loader](../RoEduNet-SIMARGL2021/simargl_preprocessing.py) |
| Thư mục tài liệu bàn giao | Năm mục mô tả đề cương, kế hoạch và bài tham khảo. Tài liệu chưa cung cấp log P0 từng seed hoặc checksum archive đã dùng. |
| Nguồn công bố năm 2021 | [Bài mô tả dữ liệu](https://doi.org/10.3390/s21134319) dùng nhãn `LABEL`. [Bản Kaggle SIMARGL2021 v1](https://www.kaggle.com/datasets/h2020simargl/simargl2021-network-intrusion-detection-dataset) có bốn `dataset-part*.csv`, 40.263.811 dòng trong [archive đã audit](simargl-public-archive.md). |
| Nguồn sensor năm 2022 | [Kaggle SIMARGL2022 v1](https://www.kaggle.com/datasets/h2020simargl/simargl2022) có đúng 20 tên từ script gốc. Đã kiểm toàn bộ 30.148.258 dòng, schema, nhãn `ALERT`, SHA-256 và CRC-32 mỗi tệp. [Manifest tổng hợp](results/simargl2022-sensor-inventory.json) |
| Bài XAI-IDS năm 2024 | [Repo tác giả](https://github.com/ogarreche/XAI_NIDS#how-to-use-the-programs) dẫn Kaggle. Bảng 5 ghi 31.433.875 mẫu, 29 đặc trưng, 3 lớp. Số mẫu này khác số đếm của cả hai archive đã xác minh. |

### Kiểm kê capture đang có trong workspace

Quét hash toàn bộ `.pcap`, `.pcapng` và `.cap` dưới `.local/data` ngày
20/12/2026 tìm được **57 đường dẫn, 47 nội dung SHA-256 duy nhất**. Mười
đường dẫn trùng hash là 10 capture IoMT-TrafficData được giữ ở cả thư mục v2
và v3; đây không phải capture độc lập mới. Danh sách đường dẫn, byte size,
SHA-256 và nhóm nguồn nằm trong [inventory hash-only](results/local-pcap-source-inventory-20261220.json).

| Nhóm nguồn | Capture paths | Bằng chứng hiện có và lý do chưa đạt holdout xác nhận |
|---|---:|---|
| CICIDS-2017 | 2 | Tuesday full PCAP và lát cắt pilot cùng một capture. Audit ghép CFM chỉ có 0/77 vector khớp đủ feature; không tạo ground-truth flow holdout ([audit](results/e6-cicids-pcap-reproduction-pilot.md)). |
| CTU-IDSEVAL-6 | 6 | Đã transfer; chỉ 8,33% CFM rows ghép được, source extractor chưa pin và publisher labels chưa được adjudicate độc lập ([report](ctu-idseval6-stage1-transfer.md)). |
| CyberFlowIoT | 4 | Các lượt gồm session 00002/Nmap 29 và session 00003/Nmap 30 trong cùng collection đã khảo sát; phép join/transfer là exploratory, không phải collection mới ([report](e6-cyberflow-external-transfer.md), [session thứ ba](cyberflow-third-session-transfer-protocol-20261220.md)). |
| GeNIS | 7 | Dùng cho transfer và packetization sensitivity; nhãn/provenance chưa adjudicate độc lập và có extractor/domain shift ([report](genis-multicapture-transfer.md), [packetization](e6-genis-packetization-corrected.md)). |
| IoMT-TrafficData | 30 | Ba bản v1/v2/v3 của cùng mười capture; v2/v3 có mười cặp file giống byte. Bản v3 có 1.984.969 eligible rows nhưng chỉ capture-level alert fraction; Net Scan bị extraction gate, không có FPR/FNR per-flow ([protocol/report](results/iomt-trafficdata-stage1-transfer-v4-20261219.md)). |
| IoT-23 | 6 | Capture 7 và 48 dừng ở support preflight; 3, 8, 21 và 34 chỉ có các phép sensitivity/transfer exploratory với join hoặc support hạn chế ([audit](results/e6-iot23-preflight-20261217.md)). |
| MedBIoT | 2 | Một benign và một Mirai C&C capture được khóa trước score; nhãn ở cấp capture, chưa adjudicate theo flow, nên không phải holdout flow-level ([protocol/report](e6-medbiot-mirai-lock-transfer.md)). |

Trong inventory hiện có không thấy một capture chưa dùng nào vừa có provenance độc lập, nhãn flow được xác minh, support Normal/Attack đủ theo protocol và extractor tương thích để đóng holdout confirmatory. Đây là kết luận chỉ trong phạm vi workspace tại thời điểm quét; nó không khẳng định không tồn tại nguồn PCAP khác bị giới hạn truy cập hoặc chưa được cấp.

**Đối chiếu lại 21/12/2026:** đã re-hash toàn bộ 57 PCAP/PCAPNG/CAP hiện có (24.911.960.314 byte); path set, kích thước và cả 57 SHA-256 khớp inventory ngày 20/12 (47 nội dung duy nhất, 0 mismatch). Workspace không có capture mới kể từ lần audit trước ([receipt](results/local-pcap-recheck-20261221.json)). Do đó không khởi tạo lại một phép holdout từ các capture đã xem.

Một nguồn ngoài inventory đáng tiền kiểm là CIC IoT-DIAD 2024: trang CIC/UNB
mô tả flow CSV trích bằng CICFlowMeter, nhưng không có archive chính thức trong
workspace. Candidate protocol hiện chỉ khóa cách tiếp cận, 15-feature map và
score-blind stop gates; chưa có label/metric target nào được đọc. Archive
chính thức được tải qua request form; third-party Parquet mirror bị loại vì
đã gộp source files và không đủ provenance theo capture. Xem [frozen transfer
protocol](cic-iot-diad-2024-transfer-protocol.md).

Hai audit công bố sau đó cùng mô tả 129 flow CSV và khoảng 19,5 triệu flows;
Fadel (2027 issue, online 2026) ghi thêm 16 capture/sub-attack groups và cho
biết trường `Label` luôn là placeholder `NeedManualLabel`. Ground-truth class
được lấy từ folder, vì thế benign background trong attack capture có thể bị
gắn Attack. Đây là giới hạn label, không chỉ là thiếu nhóm capture; mọi phép
transfer dự kiến phải báo đúng là exploratory, không phải kiểm chứng độc lập
với nhãn đã adjudicate. [Protocol/capture-aware audit
(Alkhazaleh et al.)](https://www.iieta.org/journals/ijsse/paper/10.18280/ijsse.161002)
và [identifier/label audit (Fadel)](https://doi.org/10.22266/ijies2027.0131.21).

**Kiểm tra khả dụng PCAP/session, 20/12/2026:** Kaggle public API cho SIMARGL2021
liệt kê đúng bốn tệp `dataset-part1.csv` đến `dataset-part4.csv`, tổng cộng
40.263.811 bản ghi theo archive đã audit; không có PCAP trong danh mục tệp.
Metadata response lưu ngoài Git tại
`.local/runs/simargl-capture-holdout-preflight/kaggle-dataset-metadata-20261220.json`
(SHA-256 `6fc27e0c9d3a3922a26e72793a907039df5d39757b2b0df8cd50335ebcd26028`).
[Bài gốc](https://doi.org/10.3390/s21134319) mô tả dữ liệu phát hành theo
NetFlow v9 và chỉ nói dataset sẽ được công bố trên website dự án; website
[SIMARGL hiện hành](https://simargl.eu/) không cung cấp liên kết tải PCAP.
Điều này xác nhận rằng các phép giữ part/ngày hiện tại chỉ có thể được gọi là
file/date hoặc scenario holdout từ CSV công khai. Metadata public không chứng
minh rằng không tồn tại một bản raw bị giới hạn truy cập ở nơi khác; chưa có
nguồn PCAP/session được công bố hoặc cung cấp trong workspace để nâng cấp kết
luận capture independence.

**Bằng chứng còn thiếu để tái lập P0** gồm log từng seed, danh tính split và
checksum của bản dữ liệu lịch sử. Kết quả xác minh nguồn sensor cho phép
chạy lại từ CSV công khai theo một cấu hình mới có manifest.

### Phép bổ sung theo attack scenario trong SIMARGL2021

Sau khi đối chiếu timestamp trong archive, đã chạy riêng một split R-U-Dead-Yet
train → part 3 validation → Slowloris test. Feature-hash novelty được lọc mù
nhãn; test còn 19.785 vector DoS mới và 100.538 vector Normal mới, zero overlap
feature hash giữa các split. Năm LightGBM seed đạt FNR 0% nhưng row-weighted
FPR 1,27–1,43%. Validation không có DoS; nó có 92 vector Port Scanning mới.
Test cùng archive và cùng part 2 file với một phần train, còn validation part 3
có ngày sau test. Vì vậy đây chỉ là scenario holdout nội bộ để đo riêng việc
chuyển từ R-U-Dead-Yet sang Slowloris, không phải holdout thời gian tiến, capture,
session hay xác nhận nguồn độc lập; không cộng vào mẫu số E1. Chi tiết, runtime,
manifest và verifier ở [báo cáo/receipts](simargl-public-scenario-holdout.md).

## CIC-DDoS2019 source and access audit (21/12/2026)

The official [UNB page](https://www.unb.ca/cic/datasets/ddos-2019.html)
describes PCAP plus CICFlowMeter-V3 flow CSVs and tuple/time label joins, but
the official download portal currently shows a server-error form; former direct
CSV/PCAP paths redirect to the dataset index. The checked public Kaggle mirror
exposes only attack-named train/test files and no benign file, and its license
is CC BY-NC-SA 4.0. A Mendeley V1 listing describes one aggregate CSV but no raw
PCAP inventory. No dataset rows or labels were read. The source therefore cannot
currently support a two-class PCAP-backed holdout preflight; see the [access
audit](results/cicddos2019-access-audit-20261221.md) and [structured receipt](results/cicddos2019-access-audit-20261221.json).

## CIC-DDoS2019 Mendeley transfer access recheck (21/12/2026)

The Mendeley V1 public API exposes one aggregate CSV with a pinned size and
SHA-256, but a direct unauthenticated request for its file body received a
Cloudflare challenge (HTTP 403) before any bytes were downloaded. No challenge
was bypassed; no rows or labels were read and no model was loaded or scored.
The frozen CICIDS seed-42–46 transfer protocol is preserved for a later normal
public-access retry, but this candidate remains outside E1 and has no transfer
result. See the [locked protocol](cic-ddos2019-transfer-protocol.md) and
[access recheck receipt](results/cicddos2019-transfer-access-recheck-20261221.md).

## Recheck CICIoT2023 access (21/12/2026)

The official UNB page currently describes raw PCAP and feature CSV directories,
but says supplementary processing used DPKT rather than establishing that the
published features use CICFlowMeter. The linked official download request page
currently returns “Server error. Please try again later.” No request form was
submitted, no personal data was sent, and no archive/row/label was read. This
source cannot enter preflight until the official access route works and the
feature/label mapping is audited. See the [access receipt](results/ciciot2023-access-recheck-20261221.md)
and [structured receipt](results/ciciot2023-access-recheck-20261221.json).

## Tập kiểm độc lập: ứng viên CICIDS 2018 cho mô hình CICIDS 2017

[CSE-CIC-IDS2018 tại UNB](https://www.unb.ca/cic/datasets/ids-2018.html)
và [AWS Open Data](https://registry.opendata.aws/cse-cic-ids2018/) là nguồn
xác minh được cho **một đợt thu khác**. Đã đọc có giới hạn header từ một
CSV flow đã xử lý của AWS: 80 cột, có `Timestamp` và `Label`, cả 15 tên
đối chiếu tạm thời đều có với ánh xạ một-một. **Chỉ kiểm tên cột, chưa
kiểm định ngữ nghĩa, từng ngày hay nhãn; chưa có kết quả mô hình.** Tài
liệu [nghiên cứu đối chiếu lỗi hai bản CIC](https://intrusion-detection.distrinet-research.be/CNS2022/index.html)
chỉ ra cần ghi phiên bản và kiểm chất lượng nhãn; dị bản chỉnh sửa không
được gộp với dữ liệu gốc. Không thay thế SIMARGL sensor bằng CICIDS 2018.

| Cột CICIDS 2017 của mô hình | Tên ứng viên ở header CICIDS 2018 |
|---|---|
| Packet Length Std | Pkt Len Std |
| Total Length of Bwd Packets | TotLen Bwd Pkts |
| Subflow Bwd Bytes | Subflow Bwd Byts |
| Destination Port | Dst Port |
| Packet Length Variance | Pkt Len Var |
| Bwd Packet Length Mean | Bwd Pkt Len Mean |
| Avg Bwd Segment Size | Bwd Seg Size Avg |
| Bwd Packet Length Max | Bwd Pkt Len Max |
| Init_Win_bytes_backward | Init Bwd Win Byts |
| Total Length of Fwd Packets | TotLen Fwd Pkts |
| Subflow Fwd Bytes | Subflow Fwd Byts |
| Init_Win_bytes_forward | Init Fwd Win Byts |
| Average Packet Size | Pkt Size Avg |
| Packet Length Mean | Pkt Len Mean |
| Max Packet Length | Pkt Len Max |

### Điều kiện trước khi chấm

1. Xác định cùng ngữ nghĩa, đơn vị, chiều gói, giá trị sentinel và phiên
   bản công cụ xuất cho từng cột. Chỉ kiểm header không đủ. Nếu còn cột
   mơ hồ, không áp trực tiếp checkpoint 15 cột. Một mô hình tập con cần
   được train/tune lại chỉ từ CICIDS 2017 và ghi là một protocol mới.
2. Chốt trước version, files, nhóm theo capture/ngày, mapping nhị phân
   Normal/Attack và support. Giữ timestamp/capture làm metadata, không
   làm đặc trưng dự đoán. Báo giá trị lỗi, nhãn không ánh xạ, vector trùng
   hoặc nhãn mơ hồ; đánh giá cả vector chưa thấy mà không đổi cutoff.
3. Khóa mô hình, scaler từ train và ngưỡng chỉ chọn trên validation 2017.
   Chấm dữ liệu 2018 một lần sau khi đã chốt protocol. Báo FP/Normal,
   FN/Attack và coverage theo nhóm, không dùng các bảng test đã xem hoặc
   kết quả 2018 để chọn lại ngưỡng. Chỉ gọi là đánh giá chuyển nguồn
   benchmark, không gọi là chứng nhận production.

[Kiểm ngữ nghĩa và định lượng trên các prefix](cicids-cross-version-preflight.md): chưa nạp checkpoint vì chưa xác nhận tương thích chính xác.

Sau đó đã hoàn thành một phép transfer riêng trên cặp archive **improved**
do nhóm tác giả phát hành, dùng mô hình Stage 1 7 đặc trưng được hiệu chỉnh
trên 2017 và chấm đủ 10 ngày 2018. Kết quả FNR **97,0894%** được ghi ở
[báo cáo theo ngày](cicids-improved-transfer-full.md). Nó không gỡ bỏ cảnh
báo preflight cho CSV gốc/checkpoint 15 cột và không thay E1 chính.

## Ứng viên PCAP test theo capture: CICIoMT2024

Trang [UNB CICIoMT2024](https://www.unb.ca/cic/datasets/iomt-dataset-2024.html)
mô tả 18 kịch bản tấn công trên 40 thiết bị (25 thiết bị thật, 15 mô phỏng)
thuộc các nhóm DDoS, DoS, Recon, MQTT và Spoofing; PCAP Wi-Fi/MQTT được chia
theo thư mục `train` và `test`. CSV đi kèm dùng bộ trích đặc trưng của nhà
phát hành; không ghép các cột đó trực tiếp với checkpoint CICIDS. Nếu có
archive PCAP chính thức, phép transfer có thể trích lại test captures bằng
CICFlowMeter 4.0, khóa 15 feature/transform/threshold từ CICIDS E1, và chỉ
chấm các capture trong partition test. Kết quả này sẽ là phép transfer
ngoài mẫu số E1, không thay SIMARGL2021.

Trạng thái tiền kiểm 18/12/2026: trang UNB xác nhận partition PCAP `train`/`test`
và liên kết tới form tải chính thức
[`cicresearch.ca/IOTDataset/CICIoMT2024`](https://cicresearch.ca/IOTDataset/CICIoMT2024/).
Kiểm tra lại form trả HTTP 200 nhưng nội dung hiển thị “Server error. Please
try again later.”; file HTML nhận được 10.535 byte (SHA-256
`6df6a49b408a057ac2e43fcb76d8745e92ce40ab7500d66d5fcbf6d95c35a67e`).
Workspace hiện không có `.local/data/ciciomt2024/`. Một mirror công khai được
tìm thấy chỉ có capture train và nghiên cứu độc lập ghi nhận các gói có thể
bị cắt về 128 byte; mirror đó không đáp ứng yêu cầu lấy đúng test partition
và xác minh raw-data provenance nên không được dùng. Vì vậy chưa chạy feature
extraction hay scoring. Cần archive test PCAP trực tiếp từ nguồn chính thức,
kèm file list, sizes và SHA-256, trước khi chạy transfer. Dữ liệu chỉ được giữ
trong `.local/data/ciciomt2024/`, không đưa vào Git hoặc ZIP bàn giao.

**Kiểm tra lại trực tiếp 20/12/2026:** GET chính thức qua `curl -L` trả HTTP 200,
nhưng HTML vẫn chứa “Server error. Please try again later.”. Response hiện tại
có đúng 10.535 byte và SHA-256
`6df6a49b408a057ac2e43fcb76d8745e92ce40ab7500d66d5fcbf6d95c35a67e` như lần
đã lưu. Không có link archive hay PCAP được trả về; workspace vẫn không có
`.local/data/ciciomt2024/`, nên chưa chạy extraction/scoring.

**Kiểm tra lại trực tiếp 21/12/2026:** cùng URL vẫn trả HTTP 200 với body
10.535 byte và SHA-256 không đổi; trang vẫn báo lỗi máy chủ trước các trường
thông tin người tải. Không có archive URL/PCAP; chưa chạy extraction/scoring.
Lệnh, status và hash được ghi trong [receipt](results/ciciomt2024-form-recheck-20261221.md).

**Tiền kiểm thêm 19/12/2026:** Kaggle public API có metadata cho bản Wi-Fi/MQTT
feature split riêng, gồm test Parquet 22.104.752 byte và test CSV 377.665.848
byte. Đây là feature files của bên thứ ba, không phải PCAP test. Download API
trả 404; Kaggle CLI cục bộ không khởi động vì thiếu `six`, nên không có file
local/hash để thẩm định. Đối chiếu bộ đặc trưng do UNB công bố với vector E1
15 cột cho thấy không có cơ sở ánh xạ ngữ nghĩa đầy đủ (đặc biệt thiếu
`Destination Port` và các trường CICFlowMeter có hướng); dừng trước khi đọc
nhãn hoặc chấm model. Xem [biên bản tiền kiểm](results/ciciomt-kaggle-schema-preflight-20261219.md).

**Kiểm tra lại Kaggle feature mirror ngày 21/12/2026:** file-specific public
route hiện tải được `CIC_IoMT_2024_WiFi_MQTT_test.csv` (377.665.848 byte
uncompressed) trong ZIP 25.947.645 byte; CRC/SHA-256 đã kiểm. Header 46 cột
có `label` nhưng không trùng tên chính xác với bất cứ feature nào trong vector
CICFlowMeter E1 15 cột. Không đọc nhãn/row, không load hay score model. Đây là
publisher-split feature test, không phải raw PCAP; không thay được gate tái
trích xuất capture theo CICFlowMeter hoặc holdout xác nhận của model E1. Xem
[receipt và schema gate](results/ciciomt-kaggle-test-feature-recheck-20261221.md).
Bản recheck 19/12 ghi các route tải đã trả 404; kết quả mới chỉ áp dụng cho
file-specific CSV route và không làm thay đổi quyết định schema.

**Tiền kiểm IoT-PRISM r1.3 ngày 20/12/2026:** Zenodo API hiện liệt kê archive
`ciciomt2024_v13.zip` (250.451.878 byte) và schema `features_v13.json`; chỉ
metadata và schema được truy vấn, archive dữ liệu không được tải. Schema có
các trường gần với một phần CICFlowMeter như `bytes_fwd`, `bytes_bwd`,
`len_mean`, `len_std`, `len_bwd_mean` và `init_win_fwd`/`init_win_bwd`, nhưng
không có ánh xạ tương đương đã chứng minh cho toàn bộ 15 đầu vào CICIDS E1.
`dport` được phân vai `eval_key`, không phải `feature`, trong khi
`Destination Port` là đầu vào của checkpoint E1. Các flow của release là lát
cắt một giây của bidirectional flow; tên gần giống như `len_std` không đủ để
khẳng định cùng ngữ nghĩa và đơn vị với thống kê toàn flow CICFlowMeter. Bài
mô tả release tái dựng CICIoMT từ PCAP Wi-Fi/MQTT của partition `train`, nên
archive này cũng không cung cấp test capture độc lập cho phép thử đã định.
Vì thiếu schema đầy đủ tương thích và partition test PCAP, ứng viên bị loại
trước khi tải archive, đọc nhãn, ánh xạ dữ liệu hay score model. Không thêm
kết quả vào E1 hoặc mẫu số SIMARGL2021. Schema audit có SHA-256
`7b24b7077d32cab84d39f1d6bcae0a6120eda3c10ba5efb9c05588273d7e225c`.
Nguồn hiện hành: [Zenodo IoT-PRISM r1.3](https://zenodo.org/records/24382005),
[bài mô tả và phạm vi PCAP](https://arxiv.org/abs/2612.10484), và
[trang dữ liệu UNB CICIoMT2024](https://www.unb.ca/cic/datasets/iomt-dataset-2024.html).
Kiểm tra lại form PCAP chính thức của UNB cùng ngày vẫn hiển thị “Server error.
Please try again later.”; chưa thể lấy test PCAP trực tiếp từ nhà phát hành.

Khi archive đã có, preflight hash-only (không trích feature hoặc score model)
có thể chạy bằng:

```sh
python3 scripts/audit_ciciomt2024_pcap_test.py \
  --pcap-test-root .local/data/ciciomt2024/WiFi_and_MQTT/attacks/pcap/test \
  --out .local/runs/ciciomt2024-test-pcap-inventory.json
```

Script từ chối đường dẫn train, symlink, PCAP không hợp lệ hoặc không nhận diện,
và inventory thiếu benign hay một trong năm nhóm tấn công. Nó gắn nhãn theo
tên capture của nhà phát hành; đây là nhãn cấp capture, không phải adjudication
packet-level. Sáu kiểm thử inventory dùng fixture để kiểm hành vi parser, không
tạo hay báo kết quả nghiên cứu.

## Ứng viên external PCAP: IoMT-TrafficData v1.0.0

Zenodo công bố [IoMT-TrafficData](https://zenodo.org/records/8116338) dưới CC
BY 4.0, kèm capture IP Normal và các capture theo kịch bản tấn công, cùng
bảng packet/flow đã trích. Protocol Stage 1 bổ sung khóa trước trích xuất
[`iomt-trafficdata-transfer-protocol.md`](iomt-trafficdata-transfer-protocol.md).
Chỉ mười IP PCAP được lấy theo HTTP range; CRC-32 từng ZIP member và SHA-256
được lưu trong [source manifest](results/iomt-trafficdata-source-manifest.json).
Archive đầy đủ không được tải, nên MD5 archive do Zenodo công bố chưa được tái
xác minh.

Local CICFlowMeter 4.0 hết heap ở lần chạy cả thư mục; riêng CAM Table Overflow
đọc khoảng 64,8/168,0 MB trước khi dừng ở heap 5 GB. Các lượt v1/v2 score-blind
không tạo đủ mười output hợp lệ: v1 xử lý sai SLL2, còn v2 gặp native memory
exhaustion và MIME-based PCAP detection bỏ Apache Killer. Protocol v3 khóa cách
chuẩn hóa Ethernet/SLL2 sang raw-IP và tách JVM theo capture; Colab high-RAM
hoàn tất 10/10 capture với 1.984.974 CSV rows. Audit đối chiếu đúng cách CFM
đếm dòng gồm header, rồi chặn vì 5 hàng `Protocol=0` trong Net Scan (port 0,
packet count là 40–50 mỗi chiều nhưng tổng packet-byte length bằng 0). Audit tiếp theo đối chiếu PCAP raw ghim hash: 3.287.764 gói, không có IP protocol field 0; vì vậy chưa xác định được nhóm packet nào tạo ra các hàng đó. Không nạp model và không phát sinh valid score. Xem
[v3 report](results/iomt-trafficdata-transfer-v3-20261219.md),
[audit mismatch và receipt](results/iomt-trafficdata-protocol-zero-mismatch-20261219.md),
[v3 receipt](results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json),
[v3 protocol](iomt-trafficdata-transfer-protocol-v3.md) và
[mã audit/scorer](../scripts/audit_iomt_cfm_output_v3.py).

Bảng flow của publisher không có timestamp/capture ID để tạo row-level join.
Ngay cả khi feature extraction đạt, protocol chỉ cho phép alert fractions và
score distributions theo capture; hiện không có valid score hay FPR/FNR. Phép
bổ sung này không làm thay đổi mẫu số SIMARGL2021 `LABEL` và không phải
independent holdout evidence.

## Nguồn dẫn xuất được thẩm định: IoT-PRISM release 1.3

Rà soát ngày 20–21/12/2026 IoT-PRISM release 1.3, DOI
[10.5281/zenodo.24382005](https://doi.org/10.5281/zenodo.24382005), và bài mô tả
phương pháp [arXiv:2612.10484](https://arxiv.org/abs/2612.10484). Zenodo API xác nhận
release 1.3, giấy phép CC BY 4.0; README của release nói các điều khoản nguồn
CIC vẫn áp dụng. README công bố `ciciomt2024_v13.zip` có 2.177.296 flow records,
được dựng lại từ 19 capture Wi-Fi/MQTT, kèm labels suy ra bằng luật và split
theo thời gian có gap. Kiểm tra lại ngày 21/12 chỉ đọc metadata, README,
checksum list và feature schema; archive không được tải. Receipt khóa hash của
các metadata artifact và lý do dừng tại
[preflight ngày 21/12](results/iot-prism-v13-preflight-20261221.md). SHA-256 ghi trong manifest phát hành là
`28709108a2fe463e982534207d1435b0ca2b227cc8d949c5ae0490f12aee0d23`; archive
chưa được tải hoặc kiểm checksum trong workspace.

Đây **không phải** holdout thay thế cho SIMARGL2021 hoặc CICIoMT2024 official
test: bài mô tả IoT-PRISM cho biết phần CICIoMT2024 chỉ dùng các capture train
có trong public mirror, không có official test PCAP hoặc Bluetooth captures.
Labels là rule-derived chủ yếu theo sender identity, không adjudicate từng
flow độc lập; bài báo cáo kiểm tra 782 mẫu bằng LLM reviewer, nên không coi đó
là nhãn được chuyên gia độc lập xác nhận. Các record dùng schema 209 model
features: một record là lát cắt 1 giây của bidirectional flow, còn một số
feature lấy context 10–60 giây. Đây khác đơn vị tổng hợp của các dòng
CICFlowMeter dùng khi huấn luyện checkpoint dự án; tên gần giống không chứng
minh cùng hướng gói, cửa sổ, đơn vị hay sentinel. Vì vậy không có feature
bridge đã xác minh để nạp checkpoint CICIDS 15 feature, và schema cũng khác
SIMARGL. Bài hiện là preprint; README nói mã tạo dữ liệu sẽ phát hành kèm bài
sau. Vì vậy ghi nguồn này vào danh sách đã thẩm định,
nhưng chưa tải/chấm và không cộng vào E1/E6 hoặc báo cáo transfer. Cần một
protocol feature bridge được định nghĩa trước và xác minh ngữ nghĩa nếu muốn
dùng làm nghiên cứu bổ sung.

## Candidate survey: CICIoT2023

Trang CIC/UNB công bố CICIoT2023 ở cả PCAP và CSV, với 33 kịch bản tấn công
thuộc bảy nhóm; CSV của publisher được dựng từ các cửa sổ packet bằng DPKT,
không phải schema CICFlowMeter 15 cột của checkpoint Stage 1 hiện tại.
Phương pháp gán nhãn trong bài gốc áp nhãn của kịch bản cho toàn bộ traffic
được capture trong lượt tấn công. Vì vậy PCAP là traffic thật nhưng nhãn
publisher không phải ground truth đã phân xử cho từng flow; traffic nền cùng
capture có thể nhận nhãn Attack. Nguồn này không đạt tiêu chí holdout xác nhận
cho operating-point/FNR/FPR hoặc structural E6 của dự án. Có thể nghiên cứu
capture-level transfer riêng nếu sau này khóa protocol và công bố rõ giới hạn,
nhưng không đưa vào mẫu số E1/E6 hiện tại. [Trang dataset CIC/UNB](https://www.unb.ca/cic/datasets/iotdataset-2023.html),
[bài gốc, phần thu thập và gán nhãn](https://pmc.ncbi.nlm.nih.gov/articles/PMC10346235/).

## External capture diagnostic: CTU-IDSEVAL-6 v1

CTU-IDSEVAL-6 là phép chẩn đoán ngoài miền trên sáu capture PCAP; protocol đã
được khóa trước khi tải archive đích và chấm model. Dữ liệu PCAP/Zeek được đối
chiếu với CICFlowMeter 4.0 theo tuple hai chiều và cửa sổ thời gian đã ghi trong
protocol cùng hai amendment. Preflight score-blind giữ 15.238/182.931 dòng CFM
(8,33%): 762 Normal, 12.264 Attack và 2.212 Background bị loại khỏi metric nhị
phân. Năm CICIDS E1 Stage 1 models và source thresholds được giữ nguyên; không
fit hoặc hiệu chỉnh trên đích.

Đây là bằng chứng external capture diagnostic có giá trị mô tả, nhưng chưa đủ
làm holdout xác nhận khái quát hóa: extractor nguồn CICIDS không được pin, nhãn
đích là publisher labels chưa adjudicate độc lập, và độ phủ ghép thấp, không đều.
Ba capture port-scan chỉ có 5, 2 và 84 attack rows được ghép; không capture nào
có benign support để tính AUC riêng. Kết quả transfer vì vậy chỉ áp dụng cho
phần dòng đã ghép theo protocol. Xem [protocol](ctu-idseval6-transfer-protocol.md),
[amendment 1](ctu-idseval6-transfer-protocol-amendment.md) và
[amendment 2](ctu-idseval6-transfer-protocol-amendment-2.md),
[report](ctu-idseval6-stage1-transfer.md),
[preflight receipt](results/ctu-idseval6-join-preflight-20261219.json) và
[score receipt](results/ctu-idseval6-stage1-transfer-20261219.json).

## Ứng viên ngoài workspace đã đối chiếu thêm, 20/12/2026

Hai nguồn công khai có PCAP/nhãn được kiểm tra ở mức provenance và feature
bridge, không tải hoặc chấm thêm model. **CTU-13** cung cấp bidirectional
NetFlows có nhãn, nhưng nhà phát hành nêu rõ PCAP hoàn chỉnh chỉ có cho botnet;
PCAP chứa toàn bộ traffic gồm benign/background không công bố do riêng tư.
Các flow file dùng Argus, không phải CICFlowMeter. Vì vậy không thể dựng
capture-level test feature-aligned cho bundle E1 15 cột từ PCAP đã mô tả
[nguồn CTU-13](https://www.stratosphereips.org/datasets-ctu13/).

**UNSW-NB15** công bố raw PCAP, CSV và ground truth của IXIA PerfectStorm,
nhưng 49 feature được tạo bằng Argus và Bro/Zeek, không có bridge đã xác minh
sang toàn bộ 15 đầu vào CICFlowMeter của bundle E1. Nguồn cũng mô tả khoảng
100 GB raw traffic; dung lượng local ở lần kiểm gần nhất chỉ còn khoảng 67 GiB.
Project đã có phép CICIDS→UNSW với feature subset 7 cột, được báo riêng là
transfer exploratory và FNR 95,7820%; không coi đó là xác nhận capture mới hay
điều kiện dùng lại checkpoint 15 cột [UNSW-NB15](https://research.unsw.edu.au/projects/unsw-nb15-dataset),
[kết quả transfer hiện có](cic-unsw-transfer-full.md). Không tải PCAP hoặc
chạy thêm scoring trong lần rà soát này.
