# XAI-IDS: checklist nghiệm thu và thứ tự làm tiếp

**Bổ sung CUPID, 20/12/2026:** phép Stage 1 exploratory trên human-flow CSV
đã chạy 5 frozen CICIDS E1 LightGBM seeds với model, transform và validation
threshold giữ nguyên. FNR 89,85% ± 7,00 điểm %, FPR 7,79% ± 0,45 điểm %,
AUC 0,6716 ± 0,0496 trên 247.382 publisher-labelled rows. CSV không giữ
capture/session key, phiên bản CICFlowMeter chưa được pin và nhãn chưa được
adjudicate độc lập; vì vậy đây không phải holdout xác nhận và không thay đổi
mẫu số SIMARGL2021 public `LABEL`. [Report, protocol và receipts](cupid-human-stage1-transfer-20261220.md).

**Bổ sung CTU-IDSEVAL-6, 19/12/2026:** chấm 5 model CICIDS E1 frozen qua
6 capture sau score-blind gate. Chỉ 15.238/182.931 dòng CFM ghép được (8,33%);
trên 762 Normal/12.264 Attack, FPR 0,63% nhưng FNR 85,27% ± 7,83 điểm phần
trăm. Malware-1 có ROC-AUC 0,008; AUC gộp 0,871 che khác biệt capture. Đây là
cross-dataset/cross-extractor diagnostic, nhãn publisher chưa adjudicate,
không thuộc E1 và không chứng minh holdout confirmatory/SOC utility. [Report,
protocol amendments and receipts](ctu-idseval6-stage1-transfer.md).

**Bổ sung XAI hậu kiểm, 20/12/2026:** TreeSHAP giải thích 13.026 dòng
Normal/Attack qua năm model seed frozen, sai số cộng tối đa `5.33e-14`.
Các kết quả nằm ngoài mẫu số E1/E6 và không được tính là kiểm định
faithfulness độc lập hay utility của SOC; xem [report và protocol](results/ctu-idseval6-posthoc-xai-20261220.md).

**Transfer MedBIoT Mirai lock, 20/12/2026:** gate score-blind qua với 43.685
benign và 382 C&C attack rows đủ 15 feature. Năm CICIDS E1 seed frozen cho
FPR benign **20,35% ± 44,36 điểm %** (seed 43 gần 100%) và FNR attack
**29,32% ± 0,26 điểm %**. Nhãn ở mức capture, không có adjudication từng flow;
không gộp metric giữa hai file. Đây là post-hoc external diagnostic ngoài
E1/E6, không thay holdout độc lập. PSI hậu kiểm lớn nhất là 18,00 trên
`Init_Win_bytes_backward` (benign) và 9,53 trên `Subflow Fwd Bytes` (attack),
dùng bins chỉ fit trên CICIDS source-train; không diễn giải nhân quả.
([protocol, report, receipts](e6-medbiot-mirai-lock-transfer.md)).

**Bảng chuẩn hóa E6:** [so sánh fidelity, agreement/stability, latency và feature-deletion sensitivity](e6-cross-stage-summary.md) được tính theo receipts hiện hành, giữ riêng các estimand khác nhau và ghi rõ sample SD qua model seed.

**IoMT-TrafficData v4 diagnostic:** [report](results/iomt-trafficdata-stage1-transfer-v4-20261219.md)
chấm 1.984.969 eligible CFM rows/10 captures bằng năm model CICIDS Stage 1
đóng băng; năm ICMP feature-zero rows được loại theo protocol trước scoring.
Chỉ có capture-level alert fractions, không có per-flow labels hoặc FPR/FNR.
Kết quả exploratory không đóng holdout độc lập và không đổi mẫu số E1.

**Cập nhật E6 18/12/2026:** số liệu GeNIS packetization đã được sửa sau khi phát hiện Ethernet padding bị đếm như TCP payload. Không dùng claim `+3 byte` hoặc paired Jaccard 0,785 trong ghi chú lịch sử phía dưới. Hiện có 15/100 decision flips, không có byte/window deltas, paired Jaccard 0,769. [Báo cáo corrected và receipts](e6-genis-packetization-corrected.md).

**Bổ sung tiền kiểm E6 IoT-23 v2 18/12/2026:** Capture 48 có 0 Normal; Capture 7 có 3 Normal/19 Attack; Capture 60 có 0 Normal/51 Attack sau bộ lọc TCP/có byte/duration≤120s. Cả ba dừng trước packet extraction và model scoring theo protocol khóa trước. Capture 60 v1 dừng ở header thiếu cột nhãn; v2 dùng file publisher đánh dấu labeled trước khi đọc flow rows. Xem [Capture 48](results/e6-iot23-capture48-preflight-20261218.md), [Capture 7](results/e6-iot23-capture7-preflight-20261218.md) và [Capture 60](results/e6-iot23-capture60-preflight-20261218.md); không tính vào mẫu số E1/E6.

**Bổ sung tiền kiểm Capture 34-1 19/12/2026:** parser nhận schema CTU cũ `det_label`; preflight score-blind có 12 Normal và 1.633 Attack đủ TCP payload, nhưng không đạt tối thiểu 20 mẫu mỗi lớp. Dừng trước packet extraction/scoring ([biên bản](results/e6-iot23-capture34-preflight-20261219.md), [receipt](results/e6-iot23-capture34-preflight-20261219.json)). Không thay protocol hay mẫu số E1/E6.

**Bổ sung packetization IoT-23 Capture 3:** 40 flow được khóa trước scoring; sau hai lỗi packetizer còn 19 Normal + 19 Attack strict-join. Có 24/190 model/flow decision changes qua 5 CICIDS seed; paired TreeSHAP mean per-seed Top-5 Jaccard 0,797 ± 0,027 SD, max additivity error 4,47×10⁻¹⁴; 24 lượt đổi quyết định có xác suất gần ngưỡng nhất cách cutoff tối đa 0,000629. FPR/FNR/AUC trên mẫu cân bằng đều chỉ mô tả sample, không phải capture-wide metric; publisher labels chưa được adjudicate độc lập. Đây là transfer sensitivity ngoài E1/E6, không đóng yêu cầu holdout hay SOC review ([báo cáo và receipts](e6-iot23-capture3-packetization.md), [TreeSHAP aggregate](results/e6-iot23-capture3-tree-shap-stability-20261219.json)).

**Có thể demo học thuật ngay trên NSL-KDD, chưa đủ căn cứ nghiệm thu toàn
bộ đề án hay triển khai như IDS thực tế.** Demo chứng minh một người khác có
thể train và nhận báo cáo cảnh báo từ CSV đặc trưng. Nó không chứng minh mô
hình đạt mục tiêu báo giả trên dữ liệu mới, giải thích đúng nguyên nhân, hoặc
xử lý được lưu lượng live.

**Chốt cấu hình báo cáo, 22/12/2026:** kết quả chính của Core và E2–E6 là cấu hình TabNet/k-Means SMOTE cố định (mặc định). Lượt E2/E3 dùng tham số tune trên validation ([báo cáo](e2-e3-tuned-tabnet.md)) là phép bổ sung về độ nhạy, không thay số liệu chính. Tuning đã chạy lại có gắn hash dữ liệu, mã nguồn và phiên bản thư viện; 60 trial trùng khớp lượt 21/12 ([protocol](tabnet-tuning-protocol.md)). E5 lưu được giải thích từng cảnh báo (`--save-alerts`), Core SIMARGL mới có LIME Stage 1, và báo cáo tự động từ chối khi E1/E5/E6 thiếu bộ dữ liệu.

**Kiểm tra phần mềm, 21/12/2026:** full suite trên local checkout code `be8f26b` đạt **473 passed, 0 skipped, 19 warnings trong 76,87 giây**; verifier SIMARGL strict-forward chạy vì prepared artifact local-only còn trên máy. Full suite trên source ZIP sạch có một skip vì artifact này không đóng gói; package-focused suite của source ZIP được ghi trong receipt archive. Xem [receipt checkout](results/test-suite-local-checkout-final-20261221.md), [receipt source suite](results/test-suite-final-source-archive-20261221.md) và [receipt đối soát](results/e5-stage1-lime-summary-rebuild-20261221.md). Audit liên kết trước đó rà 227 Markdown file, 1.449 local targets, 0 missing.

**Phân biệt phạm vi test:** checkout có prepared SIMARGL artifact nên chạy 473 tests; source ZIP sạch giữ một skip cho verifier artifact đó. Package-focused suite kiểm inventory archive riêng.  Regression full suite kiểm tra E5 legacy resume, CTU TreeSHAP, MedBIoT PSI/receipt binding, score-blind preflight và bốn bảng LIME theo grouped receipts. Report audit E1–E6 và ba nguồn E6 Stage 1 sinh 21 CSV, 11 PNG, 1 SVG; SIMARGL metadata correction chỉ thay hai trường mô tả và có receipt xác nhận metric/provenance không đổi. Đây là xác minh code và artifacts hiện có; các điều kiện nghiệm thu khoa học và vận hành vẫn được đánh giá riêng.

Các lượt 473/0/19 trong 121,94 giây và 102,67 giây ở receipt current-head là các mốc trước đó; xem receipt archive cuối phía trên để biết trạng thái source ZIP hiện hành.

**Bổ sung chuyển phiên bản sensor:** model Core Stage 1 SIMARGL2021 public-LABEL đã chấm nguyên trạng SIMARGL2022 v1 ALERT trên 30.148.258 publisher rows. FPR 29,27%, FNR 60,64%, ROC-AUC 0,6840; bỏ sót toàn bộ 6.425.161 DoS. Đây là negative transfer hậu kiểm vì target đã được dùng trong các phép 2022 trước đây; không thuộc mẫu số E1 và không xác nhận holdout độc lập. [Protocol](simargl-cross-version-transfer-protocol.md), [report](simargl-cross-version-transfer.md), [hash-bound receipt](results/simargl-cross-version-transfer-20261219.json).

**Bổ sung ứng viên transfer:** hai audit độc lập về CIC IoT-DIAD 2024 nêu 129 flow CSV; một mô tả thêm 16 capture/sub-attack groups. Audit nhãn ghi nhận trường `Label` placeholder, nhãn dựa trên folder và khả năng traffic nền trong attack capture bị gán Attack; đây không phải ground truth được adjudicate độc lập. Archive chính thức chưa có trong workspace và tải yêu cầu thông tin người yêu cầu; mirror Parquet đã gộp không giữ file provenance. Protocol score-blind khóa schema/stop gates nhưng chưa chạy preflight/scoring; mọi kết quả nếu có chỉ exploratory, ngoài E1 denominator. IoT-PRISM v1.3, một release derived flow mới, đã được tiền kiểm schema nhưng dừng trước download/scoring vì feature contract 15 cột E1 không khớp lát cắt một giây và `dport` là eval key; nhãn cũng rule-derived, chưa adjudicate từng record ([preflight](results/iot-prism-v13-preflight-20261221.md)). Xem [protocol và nguồn audit](cic-iot-diad-2024-transfer-protocol.md).

Đối chiếu đề cương, tài liệu bàn giao và kế hoạch hai tầng với bằng chứng
trong repo. “Đã kiểm” chỉ áp dụng cho phạm vi ghi trên hàng; “Một phần”
không đồng nghĩa đã hoàn tất pha. Không coi số test phần mềm là metric
nghiên cứu. Không nhúng tài liệu bàn giao hoặc dữ liệu riêng vào repo.

## Tiến độ theo pha

| Pha | Trạng thái | Có căn cứ | Điều kiện để chốt |
|---|---|---|---|
| P0: baseline một tầng | **Rerun hiện tại hoàn tất; P0 lịch sử vẫn không xác minh** | [Rerun P0](p0-current-rerun.md) giữ 70/70 NSL/CICIDS runs và có 35/35 SIMARGL2021 grouped-vector runs được kiểm độc lập với summary/per-class CSV và manifest/hash. SIMARGL P0 cũ đã bị thay khỏi kết luận chính vì curation bằng nhãn toàn archive trước split. Dùng `p0-multiclass-current-prepared-v2`, public v1 `LABEL`; SIMARGL2022 báo riêng. [Audit bàn giao](p0-evidence-audit.md) ghi thiếu logs lịch sử và lỗi notebook. | Đã hoàn tất baseline đa lớp đã hiệu chỉnh trong phạm vi prepared random/grouped-vector splits. Không gọi đây là phục hồi P0 cũ hoặc kiểm chứng capture độc lập; khi viết kết luận phải nêu recall lớp hiếm và giới hạn support. |
| P1: refactor runner | Đã kiểm trong luồng dựng lại NSL | [Core](core-nsl-reproduce.md): labels, validation riêng, không oversample ở chuẩn bị, FPR/FNR | Chạy hồi quy baseline P0 cùng artifact nếu cần chứng minh số cũ không đổi. |
| P2: Stage 2 | Đã kiểm theo cấu hình E2 | [40 lượt E2](e2-matched-results.md), attack-only NSL/CICIDS; có đối chứng và ghi fallback | Tách kết luận oracle khỏi end-to-end; báo lớp hiếm, trường hợp k-Means SMOTE fallback và mã one-hot phân số. |
| P3: runner hai tầng | Đã kiểm trên benchmark; demo chạy lại được | [40 lượt E3](e3-matched-results.md), [Core NSL](core-nsl-reproduce.md), [hợp đồng E1–E6](e1-e2-run-identity.md) | E3 manifest schema 2 ràng buộc wrapper/data/recipe; `done.json` kiểm lại mọi artifact hash. TabNet checkpoint resume được giữ, output dở được lưu, mặc định một worker/2 threads. Chốt giao thức trước tập test mới; không tuyên bố hai tầng thắng mặc định. |
| P4 / E1: chọn Stage 1 | **105/105 lượt trong mẫu số chính** (3 nguồn × 7 model × 5 seed); thêm **35/35 SIMARGL2022 E1 riêng**, strict-forward SIMARGL2021 **30 lượt seeded + 1 KNN exact deterministic**, part 2 file/date holdout **5 seed LightGBM** (FNR source-row weighted 46,6280%, distinct-pair 23,8700%), scenario holdout **5/5 seed**, và CTU-IDSEVAL-6 external diagnostic (báo riêng) | [35 lượt NSL](e1-nsl-full.md); [35 lượt CICIDS](e1-cic-uncapped.md); [35 lượt SIMARGL2021 grouped-vector](simargl-public-grouped-vector.md); [SIMARGL2022 capture-day](simargl2022-e1-capture-day.md); [SIMARGL2021 strict-forward](simargl-public-e1-strict-forward.md); [part 2 file/date holdout](simargl-public-part2-holdout.md); [R-U-Dead-Yet→Slowloris](simargl-public-scenario-holdout.md); [CTU-IDSEVAL-6 transfer](ctu-idseval6-stage1-transfer.md) | SIMARGL2021 public v1 `LABEL` vẫn là nguồn đã chốt. E1 chính 35-run grouped-vector giữ 2.773 conflict-vector groups cùng partition và không để feature hash qua split; verifier đối chiếu 35 JSON/log và bảng tổng hợp ([receipt](results/e1-simargl2021-grouped-vector/verification-receipt.json)). Đây vẫn là random vector split. Ma trận 35-run ban đầu có archive-wide label curation được giữ riêng trong [báo cáo lịch sử](simargl-public-e1-full.md), không còn tính vào mẫu số. Scenario holdout bổ sung đạt FNR test 0% trên 19.785 vector Slowloris mới, nhưng FPR là 1,27–1,43%; test chung archive/part với train và validation không có DoS, nên đây chưa phải capture/session holdout. CTU-IDSEVAL-6 bổ sung sáu capture mới với FNR 85,27% trên 12.264 attack rows ghép được; tuy nhiên chỉ 8,33% dòng CFM được map, source extractor CICIDS không pin, publisher labels chưa adjudicate độc lập, và hai port-scan captures chỉ có 5/2 mẫu. Đây là external capture-level diagnostic, chưa đủ xác nhận generalization ổn định. SIMARGL2022 `ALERT` báo riêng; holdout 2022 chỉ có 14 Port Scanning, không có DoS; strict-forward 2021 không có DoS và chỉ 39 Port Scanning. Part 2 file/date holdout phát hiện DoS nhưng có FNR source-row weighted 46,6280%, test giữ 2.394 conflict vectors và không có session ID/PCAP provenance đã xác minh ([báo cáo/receipt](simargl-public-part2-holdout.md)). KNN strict exact theo scikit-learn bỏ lỡ 39/39 Attack. |
| P4 / E2–E4: đối sánh và review | Đã kiểm trong phạm vi NSL/CICIDS theo dòng; chuyển nguồn còn yếu | [E2](e2-matched-results.md), [E3 theo ngân sách](e3-matched-results.md) và [E3 mặc định vs theo ngân sách](e3-native-vs-matched.md), [E4](e4-review-flag.md) và [quét ngưỡng](p4-threshold-audit.md); [TRUST Lab transfer/shift diagnosis](trustlab-transfer-full.md); [GeNIS multi-capture và shift diagnostic](genis-multicapture-transfer.md) | Cờ review không hủy alert; kiểm tải review và recall trên nguồn mới. TRUST Lab và GeNIS PSI/TreeSHAP là chẩn đoán mô tả, không xác nhận nguyên nhân. CICIDS chia dòng không thay cho split theo ngày/capture; GeNIS dùng extractor khác nên PSI cũng phản ánh khác biệt extractor. |
| P5 / E5: giải thích cảnh báo | Census Stage 1 LIME/TreeSHAP đủ 5 seed trên ba nguồn; phần E5/E6 còn giới hạn | [NSL full census 5 seed, 56.960 alert](e5-nsl-full-multiseed.md); [CICIDS full census 5 seed, 129.023 alert](e5-cicids-full-multiseed.md); [TreeSHAP Stage 1 toàn test NSL/CICIDS 5 seed](e5-stage1-multiseed.md); [Stage 1 LIME 382.190 alert, 15/15 lượt; SIMARGL grouped-vector 196.207 alert, 5 seed](e5-stage1-lime-full-census.md); [bảng tổng hợp CSV đã đối soát](results/e5-stage1-lime-summary-rebuild-20261221.md); [SIMARGL grouped-vector](e5-simargl-public-grouped-vector.md) census 5 seed; [global XAI NSL/CIC seed 42](results/core-local-cpu.md); [KernelSHAP census đủ alert đã route theo từng seed](e5-kernelshap-census.md), ngoài [mẫu phân tầng NSL](nsl-stage2-kernelshap.md) 104 và [CICIDS](cicids-stage2-kernelshap.md) 140 alert qua 5 seed | E5 dùng lại split đã dùng trong E1, chưa có capture độc lập. Stage 1 LIME có receipt full-alert; E6 Stage 1 vẫn là mẫu anchor riêng. Census không lưu một bundle row-level kết hợp mọi phương pháp/tầng. LIME fidelity và per-class nhỏ còn yếu. KernelSHAP census chỉ dùng 256 masks/seed 42 để xếp hạng; khác biệt gate/support theo model seed phải báo riêng. So sánh ổn định vẫn ở mẫu phân tầng; full coverage hoặc additivity không phải bằng chứng fidelity hay nhân quả. |
| P6 / E6: chất lượng giải thích | Đã chạy các chỉ số E6 theo kế hoạch gốc trên real test anchors trong scope: Stage 1 NSL/CICIDS/SIMARGL2021 grouped-vector và Stage 2 NSL/CICIDS, 5 model seed; Stage 2 SIMARGL ngoài thiết kế gốc | [E6 feature-deletion](e6-deletion-ablation.md): chênh lệch score-change top-5 trừ random dương ở cả 5 dataset-stage combinations, mean ± SD theo 5 seed: Stage 1 NSL TreeSHAP/LIME **+0,347/+0,219**, CICIDS **+0,311/+0,070**, SIMARGL **+0,245/+0,224**; Stage 2 NSL masks/LIME **+0,450/+0,329 grouped; +0,465 standard**, CICIDS **+0,267/+0,377**. Cùng với [real-neighbor](e6-real-neighbors.md) và [dependency-block](e6-dependency-block-perturbation.md). [Controlled PCAP test](e6-controlled-packet-testbench.md) chỉ xác minh pipeline trên dữ liệu sinh; runner hiện không tính XAI trên flow tổng hợp. GeNIS structural packetization bổ sung 20 flow/4 capture, 15/100 quyết định source-model seed thay đổi ([report/receipt](e6-genis-packetization-multiflow.md)); packetizer GeNIS đã được sửa; kết quả hiện hành có 835 variant packets và không có byte/window delta, nhưng vẫn 15/100 decision flips. No-op Scapy/CFM control xác nhận 560 packet records và 20 output CSV không đổi ([no-op report](e6-genis-packetization-noop-control.md)); xem [corrected report](e6-genis-packetization-corrected.md). IoT-23 v1 có Capture 8/34 transfer khám phá và Capture 3 packetization sensitivity; Capture 21 v2 là kết quả riêng. Label alignment theo interval/window còn exploratory. Capture 8 với model 7 feature: FNR 100%/FPR 56,15%; Capture 34 với model refit 7 feature: FNR 100%/FPR 8,49%, AUC 0,444 ± 0,113. Thêm transfer 15-feature qua CICIDS seed 42–46 bundle với ngưỡng E1 đóng băng: Capture 8 FNR 0%, FPR 100%, AUC 0,438; Capture 34 FNR 0,76% ± 0,03 pp, FPR 94,82% ± 0,20 pp, AUC 0,776 ± 0,114. Cả hai là negative operating-point results ngoài mẫu số E1; Capture 8 chỉ có C&C, Capture 34 chỉ có 1 DDoS và 1 port-scan row. IoT-23 v2 Capture 21 thử nghiệm riêng bằng 15-feature frozen bundles: FPR 90,39% ± 0,51 pp, FNR 20,0% ± 44,72 pp, AUC 0,1037 ± 0,0171 trên 849 benign/4 malicious mapped flows; chỉ 23,9% dòng CFM được giữ nên kết quả này rất bất định, hậu nghiệm và không phải holdout confirmatory hay faithfulness evidence ([v1 audit](results/e6-iot23-preflight-20261217.md), [v2 protocol](iot23-v2-capture-transfer-protocol.md), [v2 report/receipt](results/iot23-v2-capture21-transfer-20261218.md)). Đây là transfer khám phá, chưa phải faithfulness evidence ([audit và receipts](results/e6-iot23-preflight-20261217.md)). | Faithfulness qua deletion/LIME baseline, agreement, stability và runtime đã có số liệu trong phạm vi anchors và stage nêu trên. Deletion cho thấy score sensitivity cao hơn random feature groups dưới median/mode replacement; phép thay có thể tạo hybrid flow nên chưa xác nhận operational faithfulness, quan hệ nhân quả, capture/session độc lập hay tính hữu ích SOC. Real-neighbor MAE vẫn trái chiều và thấp ở LIME; GeNIS packetization follow-up 20 flow/4 capture đổi quyết định 15/100 paired comparisons (10 SMB Attack→Normal; 5 SSH Normal→Attack); kết quả corrected không có byte/window delta; lỗi trước đó là Ethernet padding bị tính thành TCP payload. No-op roundtrip giữ 560/560 packet records và 20/20 CFM outputs, nhưng bản thân control không phát hiện bug ([corrected report](e6-genis-packetization-corrected.md)). Đây là sensitivity của chuỗi packetization→extractor→model; paired TreeSHAP stability trên variants đã đo riêng, ngoài E6 denominator, không phải faithfulness hay holdout. Capture 3 packetization giữ hash directional application-byte streams nhưng không có adjudication độc lập; chưa có phép perturbation packet-level nào được xác nhận nhãn độc lập. SIMARGL grouped-vector Stage 1 có 90 anchor × 5 seed, LIME MAE 0,640 so với baseline 0,075 ([báo cáo](e6-simargl-grouped-vector-stage1.md)); result JSON còn chuỗi mô tả cũ ở `test_scope` và `limitations`, đã ghi rõ tại report; E1/input/refit hashes khớp grouped-vector manifest. SIMARGL giữ public v1 `LABEL` làm mẫu số chính, SIMARGL2022 báo riêng. Reviewer SOC là phép bổ sung tùy chọn, chưa có rating; xem [protocol](e6-soc-review-protocol.md). |
| Core: train và detect-and-explain | **Đã tái chạy clean-room NSL/CICIDS CPU và kiểm mixed/clear CLI cho cả ba nguồn chính; chưa phải gói triển khai** | [Core NSL](core-nsl-reproduce.md) và [receipt rerun 17/12](results/core-nsl-handoff-rerun-20261217.json); [Train, demo, benchmark, global XAI và hash](results/core-local-cpu.md); [XAI nền và benchmark tải đồng thời](core-async-xai.md); [Core CICIDS](core-cicids-reproduce.md), [receipt CLI](results/core-cicids-cli-post-audit-20261219.json); [Core SIMARGL public](core-simargl-reproduce.md), [receipt CLI](results/core-simargl-cli-post-audit-20261219.json), [Core SIMARGL2022 ALERT](core-simargl2022-reproduce.md) và [portability re-audit](results/simargl-core-portability-reaudit-20261217.json) | Từ thư mục bundle mới, train NSL seed 42 rồi detect-and-explain mixed 4 dòng (2 alert/2 giải thích) và clear 2 dòng (0 alert/0 Stage 2); source/code/runtime/bundle/report hashes có receipt cho NSL, CICIDS và SIMARGL2021; các lượt SIMARGL/CICIDS/NSL mixed-clear không fit lại model/ngưỡng. FPR/FNR test 8,444%/17,619%, macro-F1 hai tầng 0,62549; TabNet fit 397,495 giây trên CPU Docker hiện tại. Đây là demo tái lập, không phải SLA. SIMARGL2022 `ALERT` có adapter offline Stage 1 riêng và receipt portability bundle; test chỉ có 14 Port Scanning, không có DoS và FPR 1,385%. Chưa có PCAP/live input hay SLA; source inventory hiện có CLI. |
| P7 mở rộng | Tùy chọn | CICIDS 15 nhãn và UNSW-NB15 nằm ngoài đường găng hiện tại | Không mở rộng trước khi chốt kiểm chứng chính. |
| P8 viết báo cáo | **Bản thảo có Mở đầu, 3 chương và trích yếu PTIT đã dàn review; chưa sẵn sàng nộp** | [Bản thảo đề án](thesis-draft.md), [trích yếu 3–5 trang](thesis-extract.md), [báo cáo tổng hợp](final-research-report.md), [ma trận đề án](experiment-plan.md), [đối chiếu cơ sở đào tạo/P8](handoff-original-index.md) | Đề cương gốc xác định PTIT, lớp M25CQHT01-B, đề án thạc sĩ ứng dụng và lịch nộp dự kiến 11–17/01/2027. Appendix VII của Quyết định 550 yêu cầu tối đa 50 trang (không kể phụ lục) cho chuyên ngành kỹ thuật, format A4/TNR13/lề PTIT và thứ tự phần bắt buộc. PDF review hiện là 28 trang, gồm bìa ngoài, phụ bìa review, mục lục, danh mục viết tắt, Mở đầu, 5 bảng và hình E1; trích yếu là 4 trang tổng, gồm 3 trang nội dung. Bìa dựa trên bố cục tham khảo PTIT 2026 và chưa xác nhận bằng mẫu bìa chính thức; trang cam đoan mẫu cần tác giả kiểm tra/ký; cần rà soát bibliography/layout và được GVHD duyệt; chưa đạt nghiệm thu hình thức. |

E6 follow-up GeNIS ngoài mẫu số: sau sửa padding, paired TreeSHAP trên 20 flow × 5 seed đạt mean top-5 Jaccard 0,769 (SSH 0,543), Spearman 0,927, signed cosine 0,987; 15/100 cặp đổi quyết định và additivity tối đa 3,84×10⁻¹⁴. Diagnostic khám phá, không phải faithfulness/operational evidence; xem [corrected report](e6-genis-packetization-corrected.md).

## Ba điểm phải nói rõ khi bảo vệ

1. **Validation không phải test.** Ngân sách FPR chọn ngưỡng là **1% trên
   validation**. LightGBM gate NSL đạt **0,995%** ở validation nhưng **8,44%**
   trên test chuẩn (FNR **17,62%**, seed 42). Đây là mục tiêu nghiên cứu cần
   kiểm khi chuyển nguồn, không phải SLA production đã thống nhất.
2. **Không có kết quả đáng tin nếu chỉ báo một vế.** Với CICIDS giữ ngày,
   LightGBM test FPR dưới 1% cả bốn fold nhưng bỏ sót **77,6% đến gần
   100%**; thêm hai đối chứng vẫn không ổn định qua ngày. SIMARGL public
   strict test có **39 vector Attack mới**, chỉ Port Scanning: **1,20%**
   báo giả và **30/39** bỏ sót; không đo DoS trên ngày giữ riêng.
   Không chọn lại ngưỡng/model từ các test đã xem rồi báo như test mới.
3. **Giải thích cộng đúng điểm không đồng nghĩa ra quyết định tốt.**
   Median R² LIME pilot E6 thường chỉ **0,243** trên NSL và **0,152** trên
   CICIDS; đây là fit cục bộ trên perturbations, khác nhau về tập/thiết
   lập và không phải kết luận nguyên nhân. Masks là trọng số vô hướng.
   SIMARGL2021 public-LABEL đã đo TreeSHAP và LIME trên alert qua gate;
   không phương pháp nào đánh giá được 30 mẫu bị gate bỏ sót.

## Thứ tự để hoàn thiện

1. **Khóa gói demo.** Đã chạy clean-room từ source ZIP commit `0b4f412`,
   thư mục bundle mới và NSL-KDD hash-verified; mixed có 2/4 alert và 2
   explanation, clear có 0/2 alert và bỏ qua Stage 2. [Receipt đầy đủ](results/core-nsl-cleanroom-20261220.json)
   và [runbook](demo-nsl-runbook.md) ghi runtime, hashes và giới hạn. Đây là
   xác nhận tái lập của người thực hiện; còn chờ bên nghiệm thu chạy độc lập
   nếu cần xác nhận ngoài nhóm nghiên cứu. Diễn giải như demo offline, không
   phải PCAP/live IDS hay SLA.
2. **Khóa một bài kiểm chuyển nguồn trước khi chỉnh model.** Cố định nguồn,
   nhãn, session/capture grouping, xử lý trùng và chính sách FPR/FNR.
   Chọn cấu hình và ngưỡng từ train/validation; giữ tập mới chưa xem.
   TRUST Lab đã được dùng như một external session-labeled collection có
   Benign và 15 họ Attack, với transfer Stage 1 khóa trước score; kết quả
   FNR 99,6417% là âm tính ([báo cáo](trustlab-transfer-full.md)). Điều đó
   chưa xác nhận checkpoint E1 15 cột, Stage 2, sensor hoặc production. Không
   gọi lại fold đã xem là độc lập; chốt mức FNR chấp nhận được với bên nghiệm
   thu trước bất kỳ lượt xác nhận mới nào.
3. **Khép các phép đo E6 còn thiếu và nhóm giải thích chưa được xác nhận.** E1
   đã đủ 105/105 lượt theo scope; dùng [runner đã kiểm định danh và resume](e1-e2-run-identity.md)
   khi cần phát lại. E6 Stage 1/2 đã có phép đo thật theo lớp trên NSL/CICIDS;
   SIMARGL public-LABEL đã có E6 Stage 1 theo E1 receipt. Các chỉ số fidelity, agreement, stability và runtime trong kế hoạch gốc đã có bảng/receipt ở phạm vi này. Đã có GeNIS packetization sensitivity trên 20 flow/4 capture với 15/100 frozen decision changes (10 SMB Attack→Normal; 5 SSH Normal→Attack); ở packetizer cũ nhầm Ethernet padding là TCP payload; bản corrected đã loại bỏ sai lệch byte/window. Hai FTP variant flows cần duration tie-break. Đây là exploratory pipeline sensitivity, ngoài mẫu số E6; paired TreeSHAP stability trên variants đã được đo riêng và cũng không tính vào mẫu số. Structural packet-level đánh giá trên capture mới với nhãn flow được adjudicate độc lập vẫn mở; không đồng nhất với metric E6 hiện có. KernelSHAP TabNet
   đã được mở rộng từ mẫu phân tầng sang full census 5 seed trên NSL/CICIDS
   ([báo cáo và artifacts](e5-kernelshap-census.md)). Tiếp tục perturbation
   giữ cấu trúc và đánh giá SOC độc lập; ghi coverage, support theo lớp,
   đối chứng, độ ổn định và thời gian, không chỉ ví dụ đẹp.
4. **Chốt phần còn phụ thuộc nguồn bàn giao.** P0 lịch sử vẫn thiếu log đủ
   để xác minh, nhưng ma trận P0 hiện tại đã rerun theo protocol mới và ghi
   rõ giới hạn. SIMARGL2022 v1 `ALERT` đã chạy 35 lượt riêng theo capture-day,
   nhưng test chỉ có 14 Port Scanning và không có DoS. SIMARGL2021 public
   `LABEL` grouped-vector 35/35 vẫn giữ trong mẫu số E1 chính; protocol giữ các cặp
   nhãn xung đột cùng partition nhưng split vẫn ngẫu nhiên theo feature hash,
   không theo capture/session. Sensor `ALERT` năm 2021 và capture
   độc lập còn chưa được xác nhận. Xem [đối chiếu nguồn và ứng viên test
   độc lập](data-provenance-and-holdout.md). TRUST Lab có đủ nhóm nhãn đơn
   nhưng kết quả Stage 1 rất yếu; cần mức FNR chấp nhận được và đánh giá gắn
   với cấu hình hai tầng/sensor trước khi kết luận phạm vi hệ thống. CICIDS→CIC-ToN-IoT UQ v4 đã chạy 5 seed sau khi đối chiếu archive với inventory UQ hiện hành; FNR 99,8312%, recall 0,1688%, AUC 0,2188. Đây là negative transfer Stage 1 ngoài E1, không phải capture holdout; xem [báo cáo](cic-ton-transfer-full.md). CICIDS→CIC-UNSW external flow-file transfer cũng có FNR 95,7820%, timestamp ba ngày chưa chứng minh session/capture partition; xem [báo cáo](cic-unsw-transfer-full.md). IoT-23 v1 có Capture 8 (2.498 flows; model 7 feature: FNR 100%, FPR 56,15%) và Capture 34 (4.107 flows; model refit 7 feature: FNR 100%, FPR 8,49%, AUC 0,444 ± 0,113). Phép frozen 15-feature CICIDS bundle seed 42–46 với threshold E1 trên Capture 8 đạt FNR 0%, FPR 100%, AUC 0,438; trên Capture 34 đạt FNR 0,76% ± 0,03 pp, FPR 94,82% ± 0,20 pp, AUC 0,776 ± 0,114. Đây là transfer khám phá ngoài mẫu số E1; interval mapping còn giới hạn, Capture 8 chỉ có C&C, Capture 34 chỉ có 1 DDoS/1 port-scan row ([báo cáo](results/e6-iot23-preflight-20261217.md), [Capture 8](results/iot23-ctu8-e1-15feature-transfer-20261218.json), [Capture 34](results/iot23-ctu34-e1-15feature-transfer-20261218.json)). GeNIS PCAP transfer đã mở rộng strict tuple/window join sáu capture-run (Dos-Hulk, Brute Force SMB/SSH/FTP, DoS Slowloris/UDP; mỗi run 5 seed). FNR là 100% trên SMB và DoS UDP, khoảng 94% trên hai capture SSH và Slowloris, và dao động mạnh trên FTP; lựa chọn capture sau preflight, benign background capture dùng lặp và extractor shift khiến các kết quả vẫn là khám phá ngoài E1/E6 ([báo cáo multi-capture và receipts](genis-multicapture-transfer.md)). CyberFlowIoT-GICAP bổ sung Stage 1 transfer exploratory trên 5.662 mapped flows (một benign + một Nmap capture), 5 seed: FNR 67,625% ± 24,399 pp, FPR 0,850% ± 1,806 pp, AUC 0,9845 ± 0,0183. Publisher dùng NFStream, còn target được trích bằng CICFlowMeter 4.0; ngoài E1/E6 và không phải holdout confirmatory ([report](e6-cyberflow-external-transfer.md), [receipts](results/e6-cyberflow-stage1-transfer-20261217.json)). Follow-up score-blind sau đó trên benign session 00002 + Nmap session 29 đạt 7.956 mapped flows; FNR 52,209% ± 28,477 pp, FPR 0,783% ± 1,471 pp, AUC 0,9941 ± 0,0095. Đây vẫn là post-hoc within-dataset evidence với extractor shift, ngoài mẫu số và không phải external independent confirmation ([report](e6-cyberflow-cross-capture-followup.md), [protocol](cyberflow-cross-capture-protocol-20261219.md), [receipts](results/e6-cyberflow-cfm-join-20261219.json)). Cặp session kế tiếp benign 00003 + Nmap 30 được khóa protocol trước khi lấy target rows; strict join đạt 7.837 flows, 5 seed: FNR 52,225% ± 28,468 pp, FPR 0,534% ± 1,000 pp, AUC 0,9956 ± 0,0064. Seed recall vẫn dao động lớn; phép này post-hoc cùng dataset, ngoài E1/E6, không thay mẫu số hoặc xác nhận capture độc lập ([protocol, per-capture report và receipts](e6-cyberflow-third-session-followup.md)). CICIoMT2024 official test-PCAP chưa hiện diện trong workspace; script inventory hash-only đã thêm và có 7 fixture test. File-specific route của Kaggle feature mirror đã cho tải publisher-split test CSV (CRC/SHA đã kiểm), nhưng header 46 cột không trùng tên với bất cứ feature nào trong checkpoint E1 15 cột. Không đọc row/label hoặc score; đây không phải raw PCAP và không thay holdout E1 ([receipt](results/ciciomt-kaggle-test-feature-recheck-20261221.md)). IoMT-TrafficData v3 hoàn tất trích xuất 10/10 capture trên Colab high-RAM (1.984.974 rows), nhưng score-blind audit vẫn chặn vì 5 hàng `Protocol=0` (port 0; có 40–50 packet/chiều nhưng tổng packet-byte length bằng 0) trong Net Scan; model không được nạp, không có target score, và mẫu số SIMARGL2021 `LABEL` giữ nguyên. Xem [v3 report](results/iomt-trafficdata-transfer-v3-20261219.md), [audit receipt](results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json), [protocol](iomt-trafficdata-transfer-protocol-v3.md) và [source manifest](results/iomt-trafficdata-source-manifest.json). External transfer cho thấy recall yếu, chưa đủ để nghiệm thu toàn hệ thống.

## Chốt thêm sau rà soát độc lập

- **E1/E2:** đã tái xác nhận metadata của 105 lượt pilot E1 và 35 lượt
  NSL đầy đủ. [Runner mới](e1-e2-run-identity.md) chặn nhập nhầm dataset;
  E2 kiểm cấu hình và hàm băm artifact trước khi resume, không sửa kết quả
  cũ. Các bước downstream có verifier theo từng protocol (E3 kiểm nguồn
  E2/score, E5 kiểm split và score, E6 kiểm bundle/receipt liên quan); chưa
  có một hợp đồng danh tính và phục hồi thống nhất cho toàn chuỗi E3–E6.
  [E1 CICIDS2017 đủ 7 mô hình × 5 seed](e1-cic-uncapped.md) trên split
  chuẩn bị 925.918 dòng; 13/35 lượt vượt 1% FPR test dù đều đạt ở validation.
  Bộ SIMARGL public đã dùng không phải bộ sensor bàn giao.
- **E4/Core:** đã tích hợp [cờ xem lại tùy chọn](core-review-policy.md).
  Audit độc lập tái tính điểm cắt từ validation cho từng bundle; bật/tắt
  trên cùng model không đổi nhãn, điểm hay ID cảnh báo. Giữ đánh giá hiệu
  quả ưu tiên xem lại trên capture mới là một việc riêng.
- **E6:** Stage 2 real-neighbor có 150 NSL/191 CICIDS anchor, 5 model seed.
  Stage 1 LIME/TreeSHAP đã chạy trên cùng tập anchor: fidelity MAE, top-5
  agreement/additivity, stability, runtime và support theo lớp. Stage 1 LIME
  vượt đối chứng aggregate ở NSL, kém ở CICIDS; Stage 2 LIME kém đối chứng
  trên cả hai. SIMARGL2021 grouped-vector Stage 1 đã chạy 90 anchor × 5
  seed sau refit có parity E1; LIME MAE **0,640 ± 0,026** so với baseline
  **0,075 ± 0,003** ([báo cáo và lưu ý metadata](e6-simargl-grouped-vector-stage1.md)). Không lấy độ khớp trên nhiễu tổng hợp làm bằng chứng
  đủ; nêu support và giới hạn hàng xóm validation. Stage 2 SIMARGL nằm ngoài
  thiết kế gốc; còn thiếu perturbation giữ cấu trúc và đánh giá SOC độc lập.
  Để phát lại đúng mã băm E6 Stage 2 cũ, dùng
  [commit E6 gốc](https://github.com/VietHann/xai-ids/tree/da49c13cd230eae747f2b463d8d7734b3d4eeb83).
