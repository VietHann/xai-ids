# Audit theo 10 yêu cầu tiếp nhận dự án

**Suite mới nhất, 22/12/2026:** 553 passed, 0 skipped trên image `packet` ([receipt](results/test-suite-20261222-current-head.md)). Đoạn dưới là mốc 21/12.

**Cập nhật kiểm thử cuối:** full suite trên checkout local `be8f26b` đạt 473 passed,
0 skipped, 19 warnings trong 76,87 giây; verifier SIMARGL strict-forward dùng artifact
local-only và đã xác minh 39/39 test attack bị bỏ sót, ngoài mẫu số E1 chính. Source ZIP sạch có một skip vì artifact local-only không được đóng gói; package suite của ZIP bàn giao được ghi tại [receipt source archive](results/test-suite-final-source-archive-20261221.md). Xem [receipt checkout](results/test-suite-local-checkout-final-20261221.md).
Các số suite ở phần audit dưới đây ghi lại mốc lịch sử tương ứng. Code-level
data leakage audit đã đọc trực tiếp preprocessing, Stage 1 threshold, Stage 2
resampling và XAI background paths; focused suite đạt 50/50
([receipt và lệnh](results/data-leakage-code-audit-20261221.md)). Kết quả này
không thay cho capture/session holdout độc lập.

**Trạng thái bàn giao cập nhật 21/12/2026:** source chính, worktree và GitHub
`main` đã được đồng bộ; source ZIP/aggregate ZIP được dựng lại từ `main` và
manifest SHA-256 cùng CRC của hai ZIP đều qua kiểm tra. Recheck ngày 21/12
không thấy workflow YAML trong checkout, `gh workflow list --all` không trả
workflow và `gh run list --status in_progress` không trả job ([receipt](results/github-actions-local-only-recheck-20261221.md)).
Sau thay đổi CIC-DDoS2019 access-gate, full suite trên commit `a6226b0` đạt
**473 passed, 0 skipped, 19 warnings trong 98,81 giây**; package suite đạt
**4/4 trong 6,55 giây** sau khi refresh receipt current-head ([receipt mới](results/test-suite-20261221-a6226b0.md)).
Các suite trước đây được giữ trong [lịch sử](results/test-suite-20261221-current-head.md).
Source ZIP `6aa95f1` được giải nén sạch và đạt **472 passed, 1 skipped, 19
warnings trong 101,89 giây**; skip cần prepared SIMARGL local-only không đóng
gói ([receipt source archive](results/test-suite-source-archive-20261221.md)).
Clean-room Core NSL từ source snapshot `0b4f412` tạo bundle mới có manifest 33
file và chạy cả hai nhánh mixed/clear; test FPR/FNR là 8,444%/17,619%, macro-F1
hai tầng 0,62549. [Receipt](results/core-nsl-cleanroom-20261220.json).
Full packet suite trên commit `04fb483` đạt **473 passed, 0 skipped, 19 warnings trong 78,18 giây**; source ZIP handoff bao gồm receipt docs-only sau snapshot đã kiểm suite ([receipt](results/test-suite-20261221-current-head.md)). Source ZIP handoff đạt 472 passed, 1 skipped; package suite trong cùng bản giải nén đạt 4/4 ([receipt](results/test-suite-source-archive-20261221.md)). Skip cần prepared SIMARGL local-only không được đóng gói.
Rà soát lại 1.449 đường dẫn Markdown local trong 227 file `docs/` không thấy target thiếu; kiểm tra chỉ xác nhận path tồn tại, không kiểm anchor/external site ([receipt](results/markdown-link-audit-20261221.md)). CSV Stage 1 LIME generic đã được dựng lại từ grouped-vector SIMARGL receipts hiện hành; row cũ 379.274 rows/190.953 alert được thay bằng 380.959/196.207, và regression test so cả bốn CSV với receipts ([receipt](results/e5-stage1-lime-summary-rebuild-20261221.md)). Đây là
traceability/packaging evidence; không chứng minh capture holdout độc lập,
structural XAI faithfulness, SOC utility hay SLA. Bản thảo P8 và trích yếu
PTIT đã được dàn review; còn chờ hoàn thiện hồ sơ hình thức và review học thuật.

**Colab replay ngày 20/12/2026:** `run_study.py` đã hoàn tất chuỗi 59 lệnh,
0 lỗi; lượt xác nhận tiếp theo reused 56 report receipts. E1–E5 artifacts trên
ba benchmark đủ, E6 Stage 1 có report/receipt cho cả ba nguồn. E6 seed 42 cho
surrogate R² trung bình 0,308 NSL, 0,086 CICIDS và 0,126 SIMARGL, nên fidelity
còn yếu. SIMARGL public v1 `LABEL` vẫn là mẫu số chính; SIMARGL2022 báo riêng.
Colab replay dùng runtime thư viện khác nên không thay E1 canonical. Xem
[báo cáo, provenance, artifact inventory và giới hạn](results/colab-full-replay-20261220.md).

**E2E source ZIP, 22/12/2026:** source archive commit `3c00c34` được giải nén
riêng và chạy bằng Docker CPU trên bundle seed-42 đã có cho cả NSL-KDD,
CICIDS-2017 và SIMARGL2021 public v1 `LABEL`. Cả ba nguồn xuất mixed 4 dòng,
2 alert, 2 explanation và clear 2 dòng, không alert/giải thích; NSL/CICIDS
Stage 2 không chạy trên clear. Không train/refit và không đọc nhãn để chọn
demo. Hash archive, source, bundle, inputs và JSON/HTML nằm trong
[receipt E2E chung](results/core-three-benchmark-source-zip-e2e-20261221.json).
Đây là kiểm tra offline CSV/software branches, không phải metric đại diện,
PCAP/live test hay bằng chứng holdout độc lập.

**Colab sau khi đổi tài khoản, 21/12/2026:** read-only CLI xác nhận auth,
balance 245,35 CU, usage 0 CU/giờ và không có active assignment. Không cần
GPU cho rerun E1–E6 vì ma trận đã có receipt; các phần còn thiếu là holdout
độc lập/provenance và human review. Receipt không lưu email/account ID
([status](results/colab-status-audit-20261221-reauth.json)).

**Cập nhật P8, 21/12/2026:** đã đọc lại trang bìa/lịch đề cương PTIT, sửa
metadata từ giả định trước đó, đối chiếu Appendix VII Quyết định 550/QĐ-HV,
thêm phần Mở đầu riêng, trích yếu 3 trang nội dung và mẫu cam đoan chưa ký,
xuất PDF review 28 trang + 4 trang. Bản thảo có bìa ngoài xanh nhạt có khung/phụ bìa review theo bố cục tham khảo
PTIT 2026, mục lục, danh mục viết tắt, danh mục 5 bảng/1 hình; hình E1 được
nhúng. Bìa đã kiểm tra trực quan và dùng logo từ trang nhận diện chính thức
của PTIT; inventory bàn giao vẫn không có mẫu bìa chính thức.
Package test cho inventory/ZIP hiện hành đạt 4/4 ([receipt](results/test-suite-package-20261221-ptit-handoff.md)).
Exporter và dependency pins đã đưa vào source; [receipt dựng PDF](results/thesis-export-20261221.md)
ghi hash và bước kiểm trang. Các PDF cùng Markdown được đưa vào gói aggregate;
source archive được dựng từ `main` có exporter và nguồn trích yếu. Chưa có chữ ký cam đoan, xác nhận bìa theo mẫu PTIT chính thức hoặc duyệt học thuật; xem [bản thảo](thesis-draft.md) và [trích yếu](thesis-extract.md).

**Rà soát bản thảo P8, cập nhật 21/12/2026:** bổ sung phần Mở đầu có mục tiêu,
RQ1–RQ5, phạm vi/phương pháp và bố cục. Bibliography có 45 mục liên tục; kiểm
source thấy mọi mục đều được trích dẫn và mọi citation số đều trỏ tới mục tồn
tại. Các target Markdown nội bộ được rà bằng receipt link audit (kiểm path,
không kiểm anchor/external site). Sau lần xuất cuối, PDF 28 trang và trích yếu
4 trang được render ở 2× và kiểm tra trực quan toàn bộ; receipt ghi hash, số
trang và phạm vi rà. Thay tham chiếu suite cũ bằng receipt full-suite mới
nhất. Snapshot source commit `c8b5e1d` đã được giải nén và kiểm đúng SHA:
full suite 472 passed, 1 skipped, 19 warnings; package suite 4/4. Source ZIP
hiện hành trên `main` có thêm các cập nhật docs-only và package suite trên
đúng archive cũng đạt 4/4. Skip ở full suite cần artifact SIMARGL local-only
không nằm trong source ZIP ([source receipt](results/test-suite-source-archive-20261221.md),
[package receipt](results/test-suite-package-20261221-ptit-handoff.md)).
Spot-check lại số E1 LightGBM từ `e1-primary-test-summary`, E2 từ `e2-matched`,
E3 macro-F1 từ 80 dòng validation/test và E6 fidelity từ bảng chuẩn hóa; các
giá trị được trích trong luận văn khớp aggregate tại thời điểm đó (từ 22/12,
E2–E4 lấy theo [lượt replay mới](results/colab-full-replay-20261222.md)). Đây là rà soát
cấu trúc, citation resolution và các bảng chính, không thay phản biện học
thuật/thể thức của người hướng dẫn. Chi tiết ở [bản thảo P8](thesis-draft.md)
và [receipt xuất PDF](results/thesis-export-20261221.md).

**Bổ sung CTU-IDSEVAL-6, 19/12/2026:** diagnostic trên sáu capture đạt
preflight, rồi chấm năm model CICIDS E1 frozen một lần. FNR trung bình 85,27%
(SD seed 7,83 pp), FPR 0,63%; chỉ 8,33% CFM rows ghép được, malware-1 AUC
0,008. Đây là phép external capture diagnostic đã chạy, nhưng độ phủ thấp,
extractor CICIDS nguồn chưa pin, nhãn publisher chưa được adjudicate độc lập và
port-scan support rất nhỏ; vì vậy chưa đủ làm holdout xác nhận. Kết quả negative
transfer tăng bằng chứng về giới hạn ngoài miền, không đổi mẫu số E1. SOC review
và SLA cũng còn mở. [Report và receipts](ctu-idseval6-stage1-transfer.md).

**IoMT-TrafficData v4, 19/12/2026:** source audit JAR CICFlowMeter 4.0 cho
thấy parser IPv4 chỉ gán protocol/ports/payload cho TCP/UDP; năm row protocol 0
là ICMP feature-zero rows. Protocol v4 được ghi trước scoring, loại đúng năm
row và chấm 1.984.969 row còn lại bằng năm model E1 đóng băng. Chỉ capture-level
alert fraction hợp lệ; không có flow labels, FPR/FNR hay AUC. Đây vẫn là
transfer post-hoc, không thay SIMARGL denominator hay tạo independent holdout.
[Source finding](results/iomt-trafficdata-protocol-zero-mismatch-20261219.md),
[protocol/audit/report](results/iomt-trafficdata-stage1-transfer-v4-20261219.md).

**Các lượt suite lịch sử:** mốc 445/448 được giữ trong receipt riêng. Lượt code `04fb483` đạt 473/0/19 trong 78,18 giây; full-checkout recheck 102,67 giây là mốc lịch sử trước receipt trên code `1243c7d` và source archive `938628c`.

**Kiểm kê holdout local:** scan hash-only ngày 20/12 ghi 57 PCAP/PCAPNG paths,
47 nội dung duy nhất, trong đó mọi nhóm nguồn đã có report/preflight và không
còn capture local chưa dùng đủ điều kiện confirmatory. Phạm vi/lý do chi tiết
ở [inventory và provenance audit](data-provenance-and-holdout.md#kiểm-kê-capture-đang-có-trong-workspace).

**Bổ sung MedBIoT Mirai lock, 20/12/2026:** protocol khóa trước score, CFM
4.0 extract 43.685 benign/382 attack row đủ feature; năm CICIDS E1 seed frozen
cho FPR benign 20,35% ± 44,36 pp (seed 43: 99,70%) và FNR C&C 29,32% ± 0,26
pp. Source label là capture-level nên files được báo riêng, không có AUC gộp;
đây là post-hoc diagnostic ngoài E1/E6, không khép holdout độc lập. Xem
[protocol, report, preflight and transfer receipt](e6-medbiot-mirai-lock-transfer.md).

**Cập nhật E6 18/12/2026:** GeNIS packetization đã được rerun sau khi sửa lỗi coi Ethernet padding là TCP payload. Các claim `+3 byte` và paired TreeSHAP Jaccard 0,785 trong snapshot audit bên dưới là lỗi thời; kết quả hiện hành là không có byte/window delta, 15/100 decision flips, Jaccard 0,769. Xem [báo cáo và receipts corrected](e6-genis-packetization-corrected.md).

**Bổ sung tiền kiểm E6 IoT-23:** Capture 48 có 0 Normal; Capture 7 có 3 Normal/19 Attack; Capture 60 có 0 Normal/51 Attack; preflight Capture 34-1 trên schema CTU cũ có 12 Normal/1.633 Attack. Các capture dừng trước packet extraction/scoring vì không đủ ít nhất 20 mẫu mỗi lớp. Receipts giữ source/code/protocol hashes; Capture 60 v1 dừng tại header của file không nhãn và v2 dùng file publisher đánh dấu labeled. Các kết quả này không đóng structural E6 ([Capture 48](results/e6-iot23-capture48-preflight-20261218.md), [Capture 7](results/e6-iot23-capture7-preflight-20261218.md), [Capture 60](results/e6-iot23-capture60-preflight-20261218.md), [Capture 34](results/e6-iot23-capture34-preflight-20261219.md)).

**Bổ sung IoMT-TrafficData v3:** 10/10 PCAP hoàn tất trích xuất, tạo 1.984.974 CSV rows. Sau khi đối chiếu đúng định nghĩa log count CFM (bao gồm header), score-blind audit chỉ còn một lỗi ngữ nghĩa: năm hàng `Protocol=0` trong Net Scan, có port 0; trường packet count là 40–50 mỗi chiều nhưng tổng packet-byte length bằng 0. Model loader chưa được gọi và không có metric target. Audit source follow-up trên raw PCAP ghim hash không tìm thấy IP protocol field 0 trong 3.287.764 gói; do đó bất nhất CFM vẫn chưa được giải quyết và gate tiếp tục đóng. Xem [audit source mismatch](results/iomt-trafficdata-protocol-zero-mismatch-20261219.md), [report v3](results/iomt-trafficdata-transfer-v3-20261219.md), [audit](results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json), [protocol](iomt-trafficdata-transfer-protocol-v3.md).

**Bổ sung packetization IoT-23 Capture 3:** 40 sample flow được chọn trước score; 38 biến thể strict-join được chấm trên 5 CICIDS seed, 24/190 cặp đổi quyết định; paired TreeSHAP mean per-seed Top-5 Jaccard 0,797 ± 0,027 SD và additivity max 4,47×10⁻¹⁴; các lượt flip có xác suất gần ngưỡng nhất cách cutoff tối đa 0,000629. Kết quả balanced sample mô tả và ngoài mẫu số; nhãn là publisher Zeek, chưa được adjudicate độc lập, nên đây là sensitivity bổ sung chứ không đóng holdout/structural E6. Xem [báo cáo cùng hash-bound receipts](e6-iot23-capture3-packetization.md) và [TreeSHAP aggregate](results/e6-iot23-capture3-tree-shap-stability-20261219.json).

**Cập nhật: 20/12/2026, sau kiểm Core CLI resume theo epoch, full suite và gói kết quả.** Đây là traceability audit theo prompt tiếp nhận gốc, không phải tuyên bố nghiệm thu toàn đề án. “Đã kiểm” chỉ áp dụng cho phạm vi và artifact được dẫn.

**Mốc trước CTU, 19/12/2026:** SIMARGL-only E6 Stage 1 đã được sửa để lập kế hoạch không cần E2 manifest khi có split và E1 receipts. Suite khi đó đạt **428 passed, 0 skipped, 5 warnings trong 58,47 giây** trên source `9d10c30` ([receipt](results/test-suite-20261219-iomt-protocol-source-audit.md)); report audit E1–E6 sinh **21 CSV, 11 PNG, 1 SVG**. ZIP ở `.local/runs/final-delivery-comprehensive-audit-20261219/` là mốc trước CTU; SHA-256 ở sidecar. Suite này và ZIP đó đều là mốc lịch sử; suite mới nhất và gói bàn giao hiện hành được dẫn ở đầu audit này.

**Mốc lịch sử sau SIMARGL cross-version transfer, 19/12/2026:** trên commit `d78e4f1`, full packet suite đạt **437 passed, 0 skipped, 5 warnings trong 48,33 giây**. Receipt [ghi lệnh và runtime](results/test-suite-20261219-simargl-cross-version.md). Mốc này được supersede bởi suite 443, 445, 448 và 462 lượt; các receipt theo từng source được lưu riêng.

**Bổ sung SIMARGL cross-version transfer, 19/12/2026:** Core Stage 1 bundle SIMARGL2021 public-LABEL được giữ nguyên khi chấm đủ 20 CSV/30.148.258 rows của SIMARGL2022 v1 ALERT. Archive SHA, inventory SHA, 20 member hashes/rows, model, threshold và runner đều được kiểm; kết quả FPR 29,27%, FNR 60,64%, ROC-AUC 0,6840, với DoS recall 0%. Đây là hậu kiểm vì target SIMARGL2022 đã được dùng trong E1/Core trước đó; báo riêng, không đổi mẫu số chính. [Protocol](simargl-cross-version-transfer-protocol.md), [report](simargl-cross-version-transfer.md), [JSON receipt](results/simargl-cross-version-transfer-20261219.json).

**Lịch sử IoMT-TrafficData v1:** preflight đầu tiên phát hiện CFM không hiểu SLL2 và khóa scorer trước khi sinh kết quả hợp lệ; đã được thay thế về mặt trạng thái bởi v3 bên trên. Receipt v1 và biên bản cũ được giữ để truy vết. Không lượt score sơ khởi nào được tính vào báo cáo, và mẫu số E1 chính không đổi.

| # | Yêu cầu | Trạng thái hiện tại | Bằng chứng và phần còn mở |
|---|---|---|---|
| 1 | Giữ repo `xai-ids` làm source chính; không trộn nguyên repo bàn giao | Đã làm | Lịch sử bàn giao được giữ để truy vết; source/code hiện tại ở repo chính. Tài liệu gốc lưu tại [handoff-original](handoff-original-index.md). |
| 2 | Đọc tài liệu bàn giao, source/docs/history/tests và đối chiếu yêu cầu | Đã làm; audit đã lưu | [Checklist đối chiếu tài liệu gốc](local-research-checklist.md), [audit nội dung 5 tài liệu + 2 bài báo](source-literature-audit.md), [audit P0 lịch sử](p0-evidence-audit.md) và [chỉ mục/hash năm tài liệu](handoff-original-index.md). |
| 3 | Kiểm hiện trạng P0–P8, E1–E6, RQ1–RQ5 theo bằng chứng | Đã làm; tiếp tục cập nhật | [Checklist nghiệm thu](acceptance-checklist.md), [ma trận pha](experiment-plan.md), [báo cáo RQ1–RQ5](final-research-report.md), [bản thảo P8](thesis-draft.md) và [trích yếu PTIT](thesis-extract.md). Bản thảo và trích yếu đã dàn review theo Appendix VII; còn cần học thuật/front matter chính thức. P0 lịch sử thiếu receipt, P0 hiện tại có rerun riêng. |
| 4 | Chuyển train/test/run sang local, loại bỏ Actions train, kiểm môi trường và resume | Đã làm phần chính | [Runtime local](local-runtime.md) và [môi trường local](results/core-local-cpu.md); recheck 21/12 không thấy workflow YAML trong checkout, `gh workflow list --all` và `gh run list --status in_progress` đều trả rỗng ([receipt](results/github-actions-local-only-recheck-20261221.md)). Các lần chạy lịch sử trước khi gỡ vẫn thấy trong GitHub Actions, gồm các lần Kaggle/CICIDS thất bại. Runtime máy local là Docker CPU, không có CUDA; Colab T4 được dùng cho các job GPU đã nêu. Colab read-only audit xác nhận `run_study` XAI-IDS đã kết thúc (3 lệnh, 56 report reused); assignment có một process train khác nên không xem là tài nguyên trống và không bị dừng. [Receipt](results/colab-status-audit-20261220.json). Không có train GPU còn thiếu cho ma trận đã hoàn tất. E2 và Core CLI nay cùng tái dùng checkpoint TabNet Stage 2 theo epoch; tests kiểm parity sau interrupt và checkpoint identity mismatch. |
| 5 | Giữ kiến trúc LightGBM gate → TabNet attack-only và XAI; không LLM | Đã triển khai, một phần phạm vi dataset | [E2/E3](e2-matched-results.md) và [Core CLI](core-nsl-reproduce.md). Không tích hợp LLM. SIMARGL chỉ Stage 1/alert explanations theo thiết kế gốc; Stage 2 không thuộc scope của bộ này. |
| 6 | Hoàn thiện E1–E6 trên nguồn đã chốt, gồm bảng/metrics/giới hạn | E1–E5 có ma trận/artifacts trong phạm vi receipt; E6 có deletion/surrogate fidelity, agreement, stability và runtime theo scope; Stage 1 LIME census E5 đủ 5 seed trên 3 nguồn; SIMARGL dùng grouped-vector E1 mới (196.207 alert), tổng Stage 1 LIME 382.190 alert. FlowLint exploratory + E1 sensitivity CICIDS: loại riêng `Max Packet Length` gần như không đổi điểm; loại cả nhóm packet-size/byte làm FNR tăng lên 0,0448% trên cùng row split, không phải capture holdout. Chẩn đoán transfer TRUST Lab dùng model khóa cho thấy source Friday FNR đã 62,6854%, target FNR 99,6417%, và feature packet-size lệch mạnh; ROC frontier hậu kiểm chỉ đạt recall 0,775% ở FPR 1% và 13,19% ở FPR 10%, không dùng cutoff target để chọn model. PSI/TreeSHAP/frontier đều mô tả, không causal. Có thêm các transfer CICIDS improved→2018 (7-feature FNR 97,0894%; 15-feature E1/E2 two-stage FNR 80,24% ± 8,95 pp, FPR 8,01% ± 2,03 pp, end-to-end macro-F1 0,2778 ± 0,0797), →TRUST Lab (FNR 99,6417%) và →CIC-ToN-IoT UQ v4 (5 seed, 5.351.760 flow, FNR 99,8312%, AUC 0,2188), cùng IoT-23 Capture 8 exploratory 7-feature (5 seed, 2.498 mapped flow, FNR 100%, FPR 56,15%, AUC 0,0877); Capture 34 có 7-feature refit (FNR 100%, FPR 8,49%, AUC 0,444 ± 0,113); frozen CICIDS 15-feature transfer có FNR 0%, FPR 100%, AUC 0,438 trên Capture 8 và FNR 0,76% ± 0,03 pp, FPR 94,82% ± 0,20 pp, AUC 0,776 ± 0,114 trên Capture 34; Capture 21 v2 map 853 dòng (chỉ 4 malicious), FPR 90,39% ± 0,51 pp, FNR 20,0% ± 44,72 pp, AUC 0,1037 ± 0,0171; đều ngoài E1 với interval join khám phá; xem [v1 audit](results/e6-iot23-preflight-20261217.md), [v2 protocol/report](iot23-v2-capture-transfer-protocol.md), [v2 receipt](results/iot23-v2-capture21-transfer-20261218.json), [Capture 8 receipt](results/iot23-ctu8-e1-15feature-transfer-20261218.json), [Capture 34 receipt](results/iot23-ctu34-e1-15feature-transfer-20261218.json). CyberFlowIoT (5.662 mapped flows, 5 seed, FNR 67,625% ± 24,399 pp, AUC 0,9845 ± 0,0183), đều ngoài E1; CyberFlow chỉ có một capture Nmap và join NFStream→CICFlowMeter exploratory, xem [report](e6-cyberflow-external-transfer.md); IoT-23 dùng join interval khám phá; Capture 34 15-feature checkpoint transfer vẫn có FPR 94,82%, xem [audit](results/e6-iot23-preflight-20261217.md). E6 có metric suite theo kế hoạch gốc trên anchor thật, nhưng feature deletion là sensitivity và không xác nhận operational faithfulness vì phép thay có thể tạo hybrid flow | [E1](e1-nsl-full.md), [CICIDS](e1-cic-uncapped.md), [FlowLint audit + sensitivity](cicids-flowlint-sensitivity.md), [SIMARGL2021 public-LABEL grouped-vector](simargl-public-grouped-vector.md), [SIMARGL2022 capture-day riêng](simargl2022-e1-capture-day.md); [E2](e2-matched-results.md), [E3](e3-matched-results.md), [E4](e4-review-flag.md), [E5](e5-alert-explanations.md), [Stage 1 LIME census/receipts](e5-stage1-lime-full-census.md), [KernelSHAP full census](e5-kernelshap-census.md), [E6 real-neighbor](e6-real-neighbors.md), [E6 controlled packet testbench](e6-controlled-packet-testbench.md), [E6 feature deletion](e6-deletion-ablation.md), [CICIDS cross-source result](cicids-improved-transfer-full.md), [CICIDS two-stage result](cicids2018-two-stage-transfer.md), [TRUST Lab report/shift diagnosis](trustlab-transfer-full.md), [TRUST shift JSON](results/trustlab-shift-diagnostic-20261217.json), [TRUST frontier JSON](results/trustlab-shift-diagnostic-v2-20261217.json), [CIC-ToN-IoT v4](cic-ton-transfer-full.md). P0 hiện gồm 70/70 NSL/CICIDS và 35/35 SIMARGL grouped-vector; kết quả SIMARGL P0 cũ được giữ lịch sử và thay trong mẫu số rerun sau audit curation. Xem [P0 rerun](p0-current-rerun.md). CICIDS→CIC-UNSW có FNR 95,7820%, nhưng timestamp dates chưa xác nhận capture/session split ([report](cic-unsw-transfer-full.md)). GeNIS PCAP transfer khám phá gồm Dos-Hulk cùng năm capture Brute Force SMB/SSH/FTP, DoS Slowloris và UDP; strict tuple/window join, 5 seed với threshold source khóa. SMB/UDP FNR 100%, một số capture SSH/Slowloris khoảng 94%; dùng một benign capture lặp và chọn attack scenario sau preflight, nên không phải E1 denominator hay holdout confirmatory ([báo cáo và per-seed receipts](genis-multicapture-transfer.md)). SIMARGL strict-forward có thêm một lượt KNN exact scikit-learn trên đủ 923.449 vector train; test bỏ sót 39/39 Attack, được ghi riêng ngoài mẫu số chính. Scenario holdout bổ sung detect đủ 19.785 vector Slowloris qua năm seed, FPR row-weighted 1,27–1,43%; đây là cùng archive, validation không có DoS, không phải capture/session holdout và không cộng mẫu số ([report/receipt](simargl-public-scenario-holdout.md)). SOC review là phần bổ sung tùy chọn, chưa có rating. |
| 7 | Không leakage; báo seed, support/lớp hiếm; không dựng số liệu hoặc tuyên bố quá mức | **Lỗi chọn mẫu cũ đã được khắc phục trong E1/P0/E5/E6 SIMARGL hiện hành; capture independence và một số dữ liệu gốc vẫn giới hạn** | Runner kiểm input, split và hash; test không dùng để chọn threshold. P0 metrics NSL/CICIDS và SIMARGL grouped-vector theo seed/lớp ở [artifact tables cũ](results/p0-current-v2/) và [SIMARGL grouped](results/p0-simargl2021-grouped-v1/). NSL oversampling targets, SHAP CLI default và SHAP plot defaults nay tra ID từ tên lớp/metadata; test class order khác nhau xác nhận mapping và index ngoài phạm vi bị từ chối. Rà soát cuối phát hiện và sửa lỗi làm rơi TensorFlow seeding khỏi `set_seed()`; regression test hiện xác minh Python/NumPy/TensorFlow và op determinism. Receipt E6 cũ được đối chiếu với các source snapshot có hash, gồm [All_models](source-snapshots/All_models-9094650.py) và [SIMARGL refit](source-snapshots/e6_stage1_simargl_refit-c507af8.py). SIMARGL E1/P0 preparation cũ từng dùng nhãn toàn archive để loại 2.773 conflict-vector groups trước split; các số đó nay chỉ là lịch sử. E1/P0/E5/E6 hiện hành giữ nhóm xung đột cùng partition và không giao feature hash qua split. Lỗi curation cũ không còn nằm trong mẫu số chính, nhưng grouped-vector split vẫn không phải capture/session holdout. P0 grouped rerun giữ nhóm đó và không chia feature hash qua partition; protocol vẫn random vector, không capture/session holdout. CICIDS row split cũng có thể chứa vector lặp. Phép grouped-vector 35/35 giữ conflict-label groups, zero feature-hash overlap và nay được xác minh lại bằng [verifier cùng receipt per-file](results/e1-simargl2021-grouped-vector/verification-receipt.json), nhưng vẫn là random vector split, không phải capture/session holdout. |
| 8 | CLI train/package/load/detect/explain, JSON/HTML và chạy study/report | CLI E2E đã chạy trên NSL/CICIDS/SIMARGL Stage 1; full orchestration E1–E6 đã chạy | [Core NSL](core-nsl-reproduce.md), [Core CICIDS](core-cicids-reproduce.md), [Core SIMARGL public](core-simargl-reproduce.md), [CLI receipts NSL/CICIDS/SIMARGL](results/core-nsl-cli-post-audit-20261219.json), [CICIDS](results/core-cicids-cli-post-audit-20261219.json), [SIMARGL2021](results/core-simargl-cli-post-audit-20261219.json), [async XAI](core-async-xai.md), [Colab full replay](results/colab-full-replay-20261220.md). `run_study.py` đã hoàn tất 59/59 lệnh với 0 lỗi: E1 105 lượt, E2 40 lượt, E3 40 tổ hợp (30 report JSON cộng 10 baseline TabNet một tầng do bước prepare sinh), E4 5 reports mỗi nguồn NSL/CICIDS, E5 đủ 5 seed trên từng nguồn và E6 Stage 1 đủ 5 seed trên cả ba nguồn. Lượt xác nhận kế tiếp reuse 56 report receipts. Kế hoạch 49 lệnh ngày 18/12 và 59-lệnh plan-only trong [receipt lịch sử](results/run-study-plan-20261218.md) đã được supersede bằng replay hoàn tất ở trên. Core SIMARGL2021 portability full batch 249.293 dòng có record parity; receipt tại [reaudit](results/simargl-core-portability-reaudit-20261217.json). Core SIMARGL2022 v1 `ALERT` có adapter Stage 1 offline riêng; bundle parity đã kiểm nhưng holdout chỉ có 14 Port Scanning và không có DoS. Chưa có ingest PCAP/live traffic hay SLA; demo CSV không được xem là IDS trực tiếp. |
| 9 | Unit/integration/e2e, data/model/XAI/performance/resume checks | Đã kiểm trong phạm vi có ghi nhận | [Suite lịch sử sau Capture 21](results/test-suite-20261218-iot23-v2-capture21.md): 368 passed; suite 18/12 đạt **387 passed, 0 skipped, 4 warnings, 63,48 giây** trên image packet ([receipt](results/test-suite-20261218-simargl2022-core.md)); suite sau Core CLI audit đạt **409 passed, 0 skipped, 5 warnings, 54,12 giây** ([receipt lịch sử](results/test-suite-20261219-core-cli-audit.md)); rerun full suite trên commit `8263808` đạt **423 passed, 0 skipped, 5 warnings trong 65,39 giây** ([receipt](results/test-suite-20261219-final-verification.md)); regression IoMT xác nhận converter, CFM count semantics và scorer gate. Full suite trên code commit `04fb483` đạt **473 passed, 0 skipped, 19 warnings trong 78,18 giây**; đây là mốc lịch sử, trước full suite code `1243c7d` và source archive `938628c`; regression gồm E5 Stage 1 LIME tables/receipts, E5 legacy resume, CTU receipt/manifest, MedBIoT preflight/PSI/receipt binding, package inventory, orchestration, packetization, CICIoMT inventory, scorer integrity, IoT-23 receipts, classic-PCAP selector/extractor, CTU transfer/TreeSHAP, IoMT v4 scoring summary và E6/IoMT package inventory. Source ZIP handoff đạt 472 passed, 1 skipped do prepared SIMARGL local-only; các kiểm tra code không thay SOC review, holdout dữ liệu độc lập hay xác nhận production validity. |
| 10 | Làm việc trực tiếp, ghi tiến độ, commit theo nhóm, không xóa kết quả hợp lệ | Đang tuân thủ | Năm tài liệu gốc trong `docs/handoff-original/` được Git theo dõi và hash trong [chỉ mục](handoff-original-index.md). Model bundle, dữ liệu raw và kết quả hiệu năng từng dòng vẫn nằm ngoài Git. Các receipt suite giữ đúng mốc source riêng. Gói aggregate lịch sử có follow-up CyberFlowIoT (gồm session thứ ba), MedBIoT Mirai lock và PSI, CICIDS capture-day 140/140, CICIDS2018 full archive, SIMARGL cross-version, CTU-IDSEVAL-6/TreeSHAP và IoMT v4 aggregate. Full suite code `1243c7d` đạt 472 passed, 1 skipped (local-only SIMARGL artifact), 19 warnings; source ZIP `938628c` đạt package suite 4/4. Gói bàn giao hiện hành gồm source ZIP và archive replay Colab 2.465 file, với checksum/manifest ghi trong [handoff](HANDOFF.md). Những giới hạn khoa học và điều kiện chưa thể nghiệm thu được liệt kê bên dưới, không được ghi là hoàn tất. |

**Rà soát report generator 18/12:** receipt SIMARGL E6 Stage 1 cũ có E1 manifest `fb9f45a…`, khác manifest grouped-vector chính `11dc427…`. Verifier nay so khớp manifest E1, từ chối receipt cũ, và aggregate mới dùng `e6-stage1-simargl-grouped-vector/result.json`; SIMARGL grouped-vector LIME MAE 0,6402 ± 0,0262 so baseline 0,07523 ± 0,00321. Report đã tái xuất E6 Stage 1 cho NSL, CICIDS và SIMARGL; xem [receipt audit](results/report-generator-audit-20261218.md).

**Cập nhật P6:** paired TreeSHAP đã chạy trên 20 GeNIS original/packetized flow pairs × 5 seed; mean top-5 Jaccard 0,769 (SSH 0,543), Spearman 0,927, signed cosine 0,987, 15/100 decision flips, additivity tối đa 3,84×10⁻¹⁴. Đây là stability diagnostic cho perturbation đã ghi nhận, ngoài E6 denominator; không khép operational faithfulness do capture đã xem, nhãn chưa adjudicate độc lập và extractor shift.

## Điều kiện còn cần để tuyên bố nghiệm thu toàn bộ

1. TRUST Lab đã cung cấp thêm một tập external gồm 16 file single-class session đã pin/hash-verify và có đủ Benign cùng 15 họ Attack; transfer Stage 1 được chấm một lần với FNR 99,6417% ([report](trustlab-transfer-full.md)). Kết quả âm tính này không xác nhận checkpoint E1 15 cột, Stage 2, Core sensor SIMARGL hoặc live traffic; nó cho thấy cần cải thiện tổng quát hóa trước khi có thể xem xét triển khai.
2. Các metric E6 trong kế hoạch gốc đã được chạy trên real anchors/neighbors. Để đưa ra claim mạnh hơn về operational faithfulness, còn thiếu capture mới và xác nhận độc lập về nhãn/provenance. GeNIS hiện có sample sensitivity 20 flow/4 capture đã xem trước đó; bản packetizer corrected không còn byte/window delta, còn hai FTP variant joins cần duration tie-break. Một [controlled PCAP pipeline test](e6-controlled-packet-testbench.md) xác minh generator→CICFlowMeter→label join trên 260 flow và 60 biến thể; classifier score không đổi. Trước đây runner chưa thực hiện XAI trên flow sinh; paired TreeSHAP stability diagnostic corrected nay đo variants riêng nhưng không dùng chúng làm alert examples. Kết quả vẫn chỉ là độ nhạy cục bộ. GeNIS packetization follow-up đã mở rộng lên 20 flow/4 attack capture: 15/100 seed-level decisions đổi, trong đó 10 SMB Attack→Normal và 5 SSH Normal→Attack. TCP sequence-aware payload fingerprints khớp; lỗi padding trong packetizer đã sửa và không còn byte/window delta; hai FTP variant joins cần time/duration tie-break. No-op roundtrip giữ nguyên 560/560 packet records và 20/20 CFM CSV byte-for-byte; phép kiểm sau đó phát hiện lỗi Ethernet padding riêng trong packetizer ([report/receipt](e6-genis-packetization-noop-control.md)). Đây là độ nhạy của toàn pipeline, ngoài E6 denominator, và chưa đóng structural E6 trên capture/nhãn được adjudicate độc lập ([báo cáo corrected](e6-genis-packetization-corrected.md), [JSON corrected](results/e6-genis-packetization-multiflow-corrected-20261218.json)); xem cả [pilot một luồng](e6-genis-packetization-pilot.md) và [receipt](results/e6-genis-packetization-20261217.json). [Tiền kiểm structural perturbation](results/e6-structural-perturbation-preflight-20261216.md) ghi TRUST Lab public chỉ có flow CSV; local CICIDS có Tuesday full PCAP. Full [CICIDS PCAP audit](results/e6-cicids-pcap-reproduction-pilot.md) cho partial join exploratory: 219.809/386.846 signature matches duy nhất, nhưng 50.128 ambiguous, 112.921 không có key, có source-row reuse và 0/77 vector khớp toàn bộ feature. Đây chưa xác nhận flow/label ground truth; [JSON aggregate](results/e6-cicids-pcap-reproduction.json) lưu số liệu. Tài liệu nghiên cứu CICIDS2017 cho biết CSV publisher `*_ISCX.csv` dùng extractor cũ không còn trong source công khai, nên exact PCAP reproduction không khả thi với mã hiện có ([paper](https://www.scitepress.org/PublishedPapers/2022/107740/107740.pdf#page=3)). Muốn nâng kết luận sang operational faithfulness trên nguồn thật, cần protocol perturbation hợp lệ được lặp trên nhiều raw capture/session, nhãn/provenance được adjudicate độc lập, và hỗ trợ attack-family/capture đa dạng; packet generator tổng hợp hoặc một flow pilot không thay thế các điều kiện này.
3. Nếu muốn thêm đánh giá hữu ích với analyst, cần reviewer IDS/SOC thực hiện [protocol mù tùy chọn](e6-soc-review-protocol.md); packet 13 case đã sẵn sàng nhưng chưa có rating. Đây không phải điều kiện của đề cương bàn giao gốc.
4. SLA/throughput trên workload thực và phê duyệt nghiệm thu của bên phụ trách. Core SIMARGL2021 public và SIMARGL2022 `ALERT` hiện có adapter offline Stage 1 riêng; SIMARGL2021 vẫn giữ mẫu số chính. Chưa có live traffic.

GeNIS multi-capture follow-up now has an additional post-score shift audit using the exact seed-42 CICIDS source-training rows and frozen five-seed model hashes. It reports attack-conditional PSI and sampled TreeSHAP on missed/detected flows; attack PSI for `Total Length of Bwd Packet` ranges from 10.647 to 13.239. This helps characterize, but cannot separate extractor shift from capture shift or establish causal feature effects. The five supplemental GeNIS transfer receipts were also regenerated with capture IDs derived from their mapped rows; their full-row metrics were replayed before the diagnostic.

Không tự lấp các điều kiện trên bằng cách gọi lại test đã xem là độc lập, dùng benchmark mô phỏng làm SOC load, hoặc trình bày attribution như quan hệ nhân quả.

Gói aggregate lịch sử tại `.local/runs/final-delivery-20261220/` có 824 thành viên qua CRC và 823 mục SHA-256 trong manifest. Gói hiện hành tại `.local/runs/final-delivery-colab-20261221/` gồm source ZIP và archive Colab 2.465 file, report, checksum và manifest; không chứa raw PCAP; archive replay có model/checkpoint và score array dẫn xuất theo mẫu để tái lập, còn source ZIP không kèm dataset/output.

**Core sạch từ source ZIP:** commit `1b63f7f` được giải nén vào thư mục mới; train seed 42 từ raw NSL-KDD và chạy mixed/clear CLI trong Docker CPU. Kết quả mixed 2/4 alert và explanation; clear 0/2, không load Stage 2. FPR/FNR test 8,444%/17,619%; macro-F1 hai tầng 0,62549. Receipt hash-bound: [clean-room source ZIP run](results/core-nsl-source-zip-cleanroom-20261220.json). Mọi commit sau đó trong đoạn bàn giao này chỉ sửa tài liệu/receipt; không sửa executable source.
