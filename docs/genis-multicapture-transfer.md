# GeNIS multi-capture transfer bổ sung

**Ngày chạy:** 17/12/2026. Đây là phép transfer Stage 1 khám phá nối tiếp
[GeNIS PCAP transfer ban đầu](genis-cicids-transfer.md). Năm PCAP attack bổ sung
được trích xuất trên Colab G4 bằng CICFlowMeter 4.0; không train lại model,
không đổi cutoff theo target. Kết quả chỉ bổ sung coverage attack scenario,
không thuộc mẫu số E1 và không xác nhận E6 faithfulness hay vận hành.

## Quy trình và phạm vi

Nguồn là archive PCAPNG GeNIS đã checksum-verify ở
[Zenodo DOI 10.5281/zenodo.14919237](https://zenodo.org/records/14919237),
license CC BY 4.0. Archive 1-packets MD5 là
`5afbceaadfe3c3476f54723434d59b4a`. Năm capture được chọn sau preflight:

| PCAP | Bytes | SHA-256 | Ground-truth detail label |
|---|---:|---|---|
| `attack-bruteforce-smb.pcapng` | 16,418,576 | `3895bd463bce4863642ed53924c66c53c7f475bebe042b0356fb21924847fc6c` | `bruteforce-smb` |
| `attack-bruteforce-ssh.pcapng` | 18,518,420 | `20497f24d492aa936ce44fcdfdeed1ee2413ab5cbf7f58dbb2144bad9b00c658` | `bruteforce-ssh` |
| `attack-bruteforce-ssh-ftp.pcapng` | 30,262,616 | `438ad2779972904c5e75be8c626d4b32ec618e23a1c9261223ef8c2f1faad7b9` | `bruteforce-ftp`, `bruteforce-ssh` |
| `attack-dos-slowloris.pcapng` | 95,941,252 | `aaa2ef54330989a83e702b4005a8c3d05bd2cb7e6b29df210c9ba48840918acf` | `dos-slowloris` |
| `attack-dos-udp.pcapng` | 936,166,388 | `cec643831fa7bdf3e34d20b3dd81ff83f7c6072be2ccd3206cbd2dcb20fe1517` | `dos-udp` |

CICFlowMeter tạo lần lượt 10.088 SMB, 4.144 SSH, 15.211 SSH/FTP, 29.336
Slowloris và 65.621 UDP flow record; UDP PCAP gồm 10.175.655 packet, trong đó
10.175.630 được extractor nhận. CICFlowMeter ghi CSV 65.620 data rows cho UDP
(một record cuối trong log là tổng counter, không phải thêm một CSV row).

Mỗi flow attack chỉ được map nếu source/destination IP, protocol/port được
ground-truth chỉ định khớp và toàn bộ thời lượng flow CICFlowMeter nằm trong
attack window tương ứng, có dung sai 0.51 giây cho timestamp làm tròn. Label
detail lấy từ chính window khớp duy nhất; flow không khớp, cắt qua window,
không hợp lệ hoặc mơ hồ bị loại. Không dùng cột `Label` của CICFlowMeter.
Mỗi capture được đánh giá riêng cùng một benign-background capture (6,753
flow sau lọc); benign rows vì vậy lặp giữa các phép đo và **không** được cộng
thành mẫu độc lập hoặc gộp thành một FPR toàn GeNIS.

## Kết quả với cutoff CICIDS đã khóa

Model CICIDS-2017 LightGBM seed 42–46, bảy feature và source-only max-absolute
scaling giống transfer ban đầu. Threshold mỗi seed được chốt trên validation
CICIDS với giới hạn FPR 1%; target labels chỉ dùng để tính metric. Bảng là
mean ± sample SD qua seed; support tấn công là số flow sau strict join.

| Capture/detail label | Attack support | FNR mean ± SD | FPR benign mean ± SD |
|---|---:|---:|---:|
| Brute Force SMB | 10,000 | **100.000% ± 0.000%** | 0.1096% ± 0.0132% |
| Brute Force SSH (capture riêng) | 3,989 | **94.179% ± 0.011%** | 0.1096% ± 0.0132% |
| Brute Force FTP (SSH/FTP capture) | 6,009 | **20.479% ± 26.886%** | 0.1096% ± 0.0132% |
| Brute Force SSH (SSH/FTP capture) | 4,092 | **89.233% ± 0.033%** | 0.1096% ± 0.0132% |
| DoS Slowloris | 29,095 | **94.128% ± 0.127%** | 0.1096% ± 0.0132% |
| DoS UDP | 65,536 | **100.000% ± 0.000%** | 0.1096% ± 0.0132% |

Các kết quả cho thấy negative transfer không chỉ xuất hiện ở Hulk: Dos-UDP có AUC 0.8499 ± 0.0743 nhưng không có alert ở cutoff source trên tất cả seed, nên ROC ranking không đồng nghĩa threshold đạt recall. trên
capture SMB không seed nào phát hiện được flow attack tại threshold source;
SSH và Slowloris recall cũng thấp. FTP biến thiên mạnh qua seed (FNR từ
0% đến 49.91%), nên không nên chỉ trích mean của lớp này. Bảng không gộp
recall across captures: các capture có khác biệt class prevalence, flow count,
và hai lần đo Brute Force SSH là hai scenario khác nhau.

Per-seed metric, confusion counts, detail support, threshold, model hash,
join receipt hash và mapped CSV hash:

- [Brute Force SMB JSON](results/genis-cicids-transfer-bruteforce-smb-20261217.json)
- [Brute Force SSH JSON](results/genis-cicids-transfer-bruteforce-ssh-20261217.json)
- [Brute Force SSH/FTP JSON](results/genis-cicids-transfer-bruteforce-ssh-ftp-20261217.json)
- [DoS Slowloris JSON](results/genis-cicids-transfer-dos-slowloris-20261217.json)
- [DoS UDP JSON](results/genis-cicids-transfer-dos-udp-20261217.json)

Bảng FNR 7 lớp/capture có seed-level values và receipt fingerprints ở
[CSV summary](results/genis-transfer-summary-20261217.csv); biểu đồ mean ± SD
là [SVG FNR](results/genis-transfer-fnr-20261217.svg). Có thể tái tạo bằng
`python3 scripts/plot_genis_transfer.py`.

Join code: [`Framework/genis_cfm_join.py`](../Framework/genis_cfm_join.py).
Scoring code: [`Framework/genis_cicids_transfer.py`](../Framework/genis_cicids_transfer.py).

The transfer JSONs record `capture_ids` derived from the mapped rows. The
runner now rejects a scoring input unless it contains exactly one benign
capture and one attack capture. A post-score comparison against the frozen
CICIDS train rows found attack-conditional PSI of **10.647–13.239** for
`Total Length of Bwd Packet` across the six attack details, with the extractor
and capture limitations described separately in the
[shift diagnostic](genis-shift-diagnostic.md). The corresponding TreeSHAP
summary uses at most 2,000 actual mapped rows per decision group and seed;
full-row transfer metrics are unchanged.

## Follow-up với đủ 15 feature của checkpoint E1

Phép này dùng năm `model.joblib` Stage 1 đã lưu trong CICIDS Core bundles, không dựng model mới. Từng bundle khóa SHA model, validation/test score arrays và source data; replay inference trên đúng prepared rows khớp **từng giá trị score** trong arrays (max absolute difference 0). Với mỗi seed, feature width là 15; threshold và best iteration khớp E1 receipt, confusion counts cùng toàn bộ validation/test metrics khớp trong dung sai số thực. E1 receipt không lưu model hash để nối trực tiếp checkpoint E1 với Core bundle, nên kết luận đúng là **saved source models có E1 metric parity**; không khẳng định bitwise identity với checkpoint lịch sử. Không fit hay chỉnh threshold trên GeNIS.

Audit đã thử dựng lại `n_jobs=1` để ổn định SHA, nhưng loại biến thể đó vì seed 43 đổi một benign validation decision (846 thành 847 FP). Transfer bên dưới dùng saved bundle models, không dùng bản dựng thử.
Join dùng cùng strict tuple/window rule như phép 7 feature. Cùng support được giữ:
benign 6.753 flow mỗi capture; attack support 10.000 SMB, 3.989 SSH, 10.101
SSH/FTP, 29.095 Slowloris và 65.536 UDP. Các model nhận đủ 15 cột CICFlowMeter
đã alias sang tên CICIDS, sau đó áp dụng đúng source-only max-absolute scales
từ CICIDS train.

| Capture | Attack support | FNR mean ± SD | FPR trên cùng benign mean ± SD | AUC mean ± SD |
|---|---:|---:|---:|---:|
| Brute Force SMB | 10.000 | 60,00% ± 54,77% | 28,87% ± 14,78% | 0,6514 ± 0,1537 |
| Brute Force SSH | 3.989 | 50,16% ± 0,00% | 28,87% ± 14,78% | 0,7596 ± 0,0997 |
| Brute Force SSH/FTP (gộp capture) | 10.101 | 0,00% ± 0,00% | 28,87% ± 14,78% | 0,9997 ± 0,0003 |
| DoS Slowloris | 29.095 | 13,32% ± 1,30% | 28,87% ± 14,78% | 0,8654 ± 0,0879 |
| DoS UDP | 65.536 | 0,00% ± 0,00% | 28,87% ± 14,78% | 0,9995 ± 0,0006 |

Benign FPR bị lặp vì cùng capture dùng cho từng scenario; nó không phải năm
đánh giá benign độc lập. FPR seed-level là 45,06% ở seed 42–43 và 18,08% ở
seed 44–46. Vì vậy FNR thấp ở FTP/UDP đi kèm báo động giả lớn trên benign; SMB
còn biến thiên mạnh giữa seed. Kết quả không chứng minh vận hành đạt yêu cầu.

Đây là transfer bổ sung sau nghiệm thu E1, không đổi mẫu số, không phải
preregistered confirmatory result. Saved source model khớp E1 receipt
trên source validation/test, nhưng receipt E1 thiếu model hash để chứng minh
bitwise identity và phép parity này không khắc phục khác biệt
extractor/capture, việc chọn GeNIS sau preflight, hay khả năng lệch nhãn.
[JSON per-seed với model, Core bundle, score-manifest, E1 receipt, join và CSV hashes](results/genis-e1-15-transfer-20261217.json).
Tạo mapped CSV/receipt bằng `PYTHONPATH=Framework python scripts/map_genis_e1_15.py --prior-join-dir .local/runs/genis-multicapture-20261217/mapped --ground-truth .local/data/genis-preflight-20261217/info/0-info/genis-ground-truth.csv --benign-pcap .local/data/genis-preflight-20261217/captures/benign-background-activity.pcapng --benign-csv .local/runs/genis-preflight/cfm-output/benign-background.pcap_Flow.csv --cfm-output-dir .local/runs/genis-multicapture-20261217/cfm-output --extractor-jar .local/tools/CICFlowMeter/build/libs/CICFlowMeter-4.0.jar --native-library .local/tools/CICFlowMeter/jnetpcap/linux/jnetpcap-1.4.r1425/libjnetpcap.so --out-dir .local/runs/genis-multicapture-20261217/mapped-e1-15`, rồi scoring bằng Docker image `xai-ids:benchmark` với `PYTHONPATH=/work/Framework`.

Mapping hỗ trợ 15 feature qua `--e1-15-features` trong
[`genis_cfm_join.py`](../Framework/genis_cfm_join.py); scoring script là
[`score_genis_e1_15_transfer.py`](../scripts/score_genis_e1_15_transfer.py).

## Giới hạn

- Các PCAP được chọn sau preflight, không preregister; đây là phân tích khám
  phá. Capture pair không đại diện đầy đủ GeNIS hoặc mạng thực.
- Benign capture giống nhau giữa năm phép đo; FPR giống nhau là cùng nền dữ
  liệu, không phải bốn lần xác nhận độc lập.
- Publisher ground-truth windows được ghép với CICFlowMeter 4.0 flows; điều
  này không tái tạo HERA flow rows one-to-one. Flow gần biên có thể nhạy với
  timestamp rounding.
- CICFlowMeter 4.0 khác extractor của CICIDS-2017; extractor/feature shift
  vẫn có thể gây ra một phần lỗi.
- Chỉ đánh giá CICIDS Stage 1 transfer. Không xác nhận bitwise identity với E1 checkpoint 15 feature gốc, Stage 2, XAI
  faithfulness, sensor `ALERT`, hoặc production SLA.
