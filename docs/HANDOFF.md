# XAI-IDS | Bàn giao cho người tiếp quản

**Cập nhật bằng chứng ngày 14/12/2026.** **`main` là mốc chính để tiếp quản** repo `VietHann/xai-ids`; các commit audit/local mới nằm sau mốc bàn giao trước tích hợp [`19169d5`](https://github.com/VietHann/xai-ids/tree/19169d559551bc30aab67319cd13e6101bea2883). Không cần gộp các nhánh lịch sử; bắt đầu từ `main` và chỉ dùng một nhánh làm việc cho thay đổi kế tiếp.

**Đã kiểm trên local:** train CPU từ đầu cho NSL/CICIDS seed 42; CLI mixed/clear, JSON quyết định trước XAI, XAI toàn cục trên toàn test, E1 **105/105 lượt**, E5 full census ba phương pháp NSL và CICIDS **5 seed / 185.983 alert tổng**, TreeSHAP Stage 1 census 5 seed trên cả ba nguồn, E6 Stage 2 real-neighbor **150 NSL + 191 CICIDS anchor × 5 model seed** chạy trên Colab Tesla T4 kèm donor stress test 8 donor/anchor, E6 Stage 1 LIME/TreeSHAP trên cùng số anchor, tổng hợp E1–E6 thành tối đa **16 CSV/9 hình**, async XAI success/failure/parity và benchmark 5 lượt tải đồng thời, cùng full software suite (số mới nhất ở checklist). Năm tài liệu bàn giao gốc được chép local và có hash trong [chỉ mục](handoff-original-index.md). **Chưa đủ căn cứ nghiệm thu toàn bộ hoặc triển khai thực tế:** SIMARGL public v1 dùng `LABEL`, khác sensor `ALERT`; nhãn toàn archive được dùng trước split để curation, split ma trận theo vector, trong khi strict holdout theo thời gian chỉ có 39 vector Attack mới và không có DoS ở validation/test. Sensor SIMARGL2022 v1 được báo riêng. Xem [E1 SIMARGL](simargl-public-e1-full.md), [E5 NSL full 5 seed](e5-nsl-full-multiseed.md), [E5 CICIDS full 5 seed](e5-cicids-full-multiseed.md), [E5 TreeSHAP đa seed](e5-stage1-multiseed.md), [E5 SIMARGL](e5-simargl-public.md), [E6 real-neighbor mở rộng](e6-real-neighbors.md), [XAI nền và benchmark](core-async-xai.md), [runbook Colab GPU](colab-gpu.md), [biên bản local](results/core-local-cpu.md), [đối chiếu nguồn](data-provenance-and-holdout.md) và [checklist tiếp nhận](local-research-checklist.md).

## 1. Đề án và luồng chạy thực tế

Đề tài: **nghiên cứu và ứng dụng XAI để diễn giải cảnh báo phát hiện xâm nhập mạng**. Căn cứ: [5 tài liệu bàn giao trên Drive](https://drive.google.com/drive/folders/1bTspNqiLci3KY_Z7Oadvy24GxE_OU78N?usp=sharing), [ma trận yêu cầu](experiment-plan.md) và [checklist nghiệm thu](acceptance-checklist.md). Bài báo tham khảo và bảng trung bình của bên bàn giao không phải kết quả mới của repo. Checklist và các runbook ghi theo từng thời điểm; khi gặp dòng “chưa chạy”, đối chiếu bản kết quả cuối được liên kết dưới đây.

1. **Chuẩn bị:** kiểm schema/nhãn, giữ tập train/validation/test riêng; chỉ fit scaler và encoder trên train. NSL giữ test chính thức (Normal + 4 nhóm Attack); CICIDS2017 dùng 7 nhóm kể cả BENIGN. Không SMOTE trước khi chia dữ liệu.
2. **Tầng 1:** LightGBM chấm xác suất Attack; chọn ngưỡng trên validation theo ngân sách FPR, đóng băng trước test. Mục tiêu **1% trên validation** trong các thực nghiệm này không phải SLA trên capture mới. FPR = FP / số Normal; FNR = FN / số Attack.
3. **Tầng 2:** chỉ học trên những dòng **thật sự là Attack** của tập train; k-Means SMOTE chỉ áp dụng khi train. Khi suy luận, chỉ dòng qua cổng mới vào TabNet để gán dạng Attack. Đánh giá *oracle* E2 biết trước dòng là Attack; đánh giá *end-to-end* E3 tính cả lỗi cổng và sai loại. Một tấn công bị cổng cho qua như Normal sẽ không có giải thích cảnh báo ở tầng 2.
4. **Giải thích:** TreeSHAP diễn giải điểm tầng 1 trên thang raw margin; TabNet Masks cho biết mức chọn đặc trưng (không có dấu tác động); LIME xấp xỉ xác suất của **lớp tầng 2 dự đoán** trong lân cận. Ba phần cùng ID cảnh báo. Cờ xem lại tùy chọn dùng độ tin cậy tầng 2, không sửa điểm/nhãn hoặc hủy cảnh báo. Đầu vào Core là **flow CSV đúng schema**, không phải PCAP, mạng live hay hệ thống tự chặn.

## 2. Tiến độ: đã làm, bằng chứng, giới hạn

| Hạng mục | Đã kiểm chứng | Phần chưa được chứng minh |
|---|---|---|
| **P0–P3: nền ban đầu** | P0 được bàn giao là 7 mô hình một tầng × 5 seed × 3 bộ; P1 có refactor/FPR/FNR và mapping Normal; P2 đưa TabNet, attack-only và các resampler vào runner (`41691e2`); P3 có cổng hai tầng, chọn ngưỡng và phân tích lỗi (`1fdba48`). | P0 chỉ có số tổng hợp từ bên bàn giao; thiếu log từng seed và provenance để xác nhận toàn bộ. E1 là phân loại **nhị phân**, không dùng E1 thay P0. |
| **P4/E1: chọn tầng 1** | [Pilot 105 lượt có giới hạn dòng](e1-stage1-pilot.md) và ba ma trận đầy đủ: [35/35 NSL](e1-nsl-full.md), [35/35 CICIDS2017](e1-cic-uncapped.md), [35/35 SIMARGL2021 public-LABEL](simargl-public-e1-full.md). Mỗi ma trận 7 mô hình × seed 42–46; MLP/DNN tối đa 30 epoch, patience 5. | **105/105 lượt** trên các nguồn được người dùng chốt. SIMARGL2022 vẫn báo riêng. Kết quả SIMARGL2021 là split ngẫu nhiên theo vector, không thay strict holdout theo capture; strict part holdout chỉ có 39 vector Attack mới và không có DoS ở validation/test. |
| **P4/E2: dạng tấn công, oracle** | [40/40 lượt](e2-matched-results.md): NSL + CICIDS × 5 seed × (TabNet không resample, SMOTE, k-Means SMOTE, LightGBM attack-only). Macro-F1 test của TabNet+k-Means / LightGBM: NSL **0,5882 / 0,7000**; CICIDS **0,6676 / 0,9815**. NSL U2R có 67 mẫu: recall tương ứng **56,72% / 46,27%**. | So ngân sách cập nhật gần bằng nhau, không phải mọi lượt đều bằng số bước. Có fallback sang SMOTE theo lớp/seed và giá trị phân số trong one-hot tổng hợp; báo phương pháp thực sự đã dùng. CICIDS chia dòng. Không suy ra hiệu năng toàn hệ hoặc đổi kiến trúc từ bảng E2. |
| **P4/E3: toàn hệ hai tầng** | [40 tổ hợp bộ/hệ/seed theo ngân sách](e3-matched-results.md); [replay hai chính sách](e3-native-vs-matched.md) cho 160 hàng chỉ số (2 split × 2 chính sách), không phải 160 lần train. Trên CICIDS, macro-F1 hai tầng với LightGBM tầng 2 / LightGBM một tầng: **0,9095 / 0,8929** mặc định, **0,6000 / 0,6447** theo ngân sách. Hai tầng với TabNet+k-Means thấp hơn LightGBM một tầng ở cả hai chính sách. | Một tầng mặc định lấy argmax, không đồng nhất với cổng hai tầng ngưỡng 0,5. Không chọn chính sách từ test. Chưa chứng minh nhận dạng dạng tấn công trên capture độc lập. |
| **P4/E4: ngưỡng và ưu tiên review** | [Quét ngưỡng](p4-threshold-audit.md), [5 seed và 3 mức tải](e4-review-flag.md). Mục tiêu review 10% trên validation: ở CICIDS trung bình gắn cờ 10,27% alert test, thu hồi 57,69% báo giả; ở NSL phải xem 29,52% alert, chỉ 9,62% số được gắn cờ là báo giả. [Đã tích hợp vào Core](core-review-policy.md); bật/tắt trên cùng model không đổi quyết định. | Cờ là gợi ý xem lại khi xác suất cao nhất của các lớp Attack thấp; không phải xác suất “đây là báo giả”. Không có cutoff chung hoặc tải review đã cam kết trên nguồn mới. |
| **P5/E5: từng cảnh báo** | [NSL](e5-nsl-full-multiseed.md): full census 3 phương pháp cho **11.392/11.392** cảnh báo ở mỗi seed 42–46 (56.960 tổng); [CICIDS](e5-cicids-full-multiseed.md): **129.023/129.023** cảnh báo cho năm seed. Bổ sung [TreeSHAP Stage 1 census 5 seed trên NSL/CICIDS](e5-stage1-multiseed.md) và [SIMARGL public](e5-simargl-public.md). Có [LIME tầng 1 NSL](nsl-stage1-lime.md), [KernelSHAP tầng 2 trên 8 cảnh báo NSL](nsl-stage2-kernelshap.md), và [global TreeSHAP/masks NSL/CIC](results/core-local-cpu.md). | E5 full CICIDS end-to-end macro-F1 0,5406 ± 0,0356; LIME R² p50 trung bình 0,2060 ± 0,0450. Support nhỏ và precision/F1 thấp ở Web Attack/Infiltration; NSL LIME p50 biến thiên 0,035–0,538 giữa seed. Coverage không chứng minh fidelity hay nguyên nhân; SIMARGL dùng public-LABEL với pre-split curation, không phải sensor/capture độc lập. Không có SLA. |
| **P6/E6: chất lượng XAI** | [Stage 2](e6-real-neighbors.md) có 150 NSL/191 CICIDS anchor × 5 model seed × 3 LIME seed, chạy Colab Tesla T4; donor stress test thay top-5 cho đổi xác suất lớn hơn random ở ba biến thể (paired delta **0,1269 / 0,1779 / 0,0419**). E6 Stage 1 đo fidelity LIME, top-5 Jaccard với TreeSHAP, stability, latency và additivity. LIME MAE/baseline: NSL **0,244/0,400**, CICIDS **0,630/0,212**, SIMARGL public-LABEL **0,449/0,097** (90 anchor, 5 seed và refit parity E1). Stage 2 NSL **0,376/0,336**, CICIDS **0,452/0,132**. Report có thể xuất 16 CSV/9 PNG với cả ba Stage 1 receipts. | Lợi thế Stage 1 âm mạnh trên CICIDS và SIMARGL; NSL dương theo protocol E6 trước đó. Stage 2 aggregate âm ở cả hai bộ. Donor test là stress test, không chứng minh attribution hay quan hệ nhân quả; phép ghép có thể vi phạm ràng buộc flow. Hàng xóm validation có thể dùng lại; validation đã tham gia chọn model; không phải capture độc lập. Chưa có E6 Stage 2 SIMARGL, coverage explainer/tầng hoàn chỉnh hoặc đánh giá SOC. |
| **Core và P7/P8** | [Core NSL](core-nsl-reproduce.md), [Core CICIDS](core-cicids-reproduce.md): train từ nguồn, khóa schema/transform/model/ngưỡng, detect-and-explain CSV không nhãn ra JSON/HTML trên CPU. Local chạy lại mới seed 42, demo mixed/clear, cờ review, bundle di chuyển, async XAI và [benchmark 5 lượt](core-async-xai.md); [biên bản cùng hash](results/core-local-cpu.md). | Chưa có Core raw SIMARGL hoặc tích hợp live. Một seed xác nhận đường chạy, không thay ma trận nhiều seed. Báo cáo/bảo vệ chưa nghiệm thu. CICIDS 15 nhãn, UNSW-NB15 là **tùy chọn**; dashboard và diễn giải sinh bởi LLM không phải điều kiện để chốt phần chính. |

### Đọc đúng bốn loại bằng chứng dữ liệu

- **NSL-KDD chính thức:** 113.375 train / 12.598 validation / 22.544 test. LightGBM seed 42 có FPR validation **0,995%** nhưng test **8,44%**, FNR **17,62%**; cả 35 lượt E1 đều vượt 1% FPR test. Giữ `KDDTest+` nguyên, không cho trường difficulty hoặc nhãn vào đặc trưng.
- **CICIDS2017 gốc, chia dòng:** 8 CSV; còn 925.918 dòng sau lọc và bỏ trùng (555.550 / 92.592 / 277.776). E1 đủ 35 lượt, cả 35 đạt FPR ≤ 1% trên validation nhưng **13/35** vượt trên test. LightGBM có FNR validation trung bình thấp nhất: test FPR **1,0281%**, FNR **0,0078%**; RF **0,9863% / 0,0155%**. Có 7.352 dòng test khớp vector 15 đặc trưng đã thấy ở train. [Từng seed, counts, ngưỡng, thời gian](results/e1-cic-uncapped/runs.json) · [mean và SD](results/e1-cic-uncapped/summary.csv). Với [12 lượt giữ ngày](cicids-day-baselines.md), LightGBM có FPR dưới 1% trên cả bốn fold nhưng FNR **77,6% đến gần 100%**. Hai thiết kế không thay được nhau.
- **CICIDS2017 improved → CICIDS2018 improved:** phép kiểm bổ sung **chỉ tầng 1**, 7 đặc trưng, khác checkpoint 15 cột của E1. Seed 42, train 1.552.419 dòng thứ Hai–Năm 2017, hiệu chỉnh 547.557 dòng thứ Sáu; ngưỡng cố định `0.8671401323482899`. Attempted tính là Normal. **63.195.145 dòng, đủ 10/10 ngày**, đã kiểm CRC và support: **20.564 FP / 59.659.723 Normal (0,0345%)**, **3.432.520 FN / 3.535.422 Attack (97,0894%)**. Ba ngày không phát hiện bất kỳ dòng Attack nào. Nếu chỉ giữ vector chưa thấy ở 2017, FNR **97,1196%**. [Kết quả từng ngày và độ nhạy](cicids-improved-transfer-full.md) · [JSON tổng hợp](results/cicids-improved-transfer-full.json) · [runbook tái lập](cicids-improved-transfer-run.md). Không cần tải lại 2018 để tiếp quản hoặc dựng demo.
- **SIMARGL:** người dùng chốt giữ SIMARGL2021 trong mẫu số và dùng archive public v1 (`LABEL`) cho E1; **35/35 lượt** đã hoàn tất ([bảng kết quả, support và hash](simargl-public-e1-full.md)). Đây không phải schema sensor `ALERT`. [Baseline strict theo thời gian](simargl-forward-stage1.md) chỉ có 39 vector Attack test mới (Port Scanning), không có DoS ở validation/test, nên chưa xác nhận chuyển capture đủ lớp. Sensor `ALERT` đã kiểm là H2020 SIMARGL2022 v1; báo riêng. [Đối chiếu nguồn/schema](data-provenance-and-holdout.md).

## 3. Cách kiểm và chạy lại từ máy khác

Tất cả lệnh dưới đây chạy **từ gốc checkout**. Git có code, test, manifest và báo cáo tổng hợp; không có gói đủ ba dataset, checkpoint tin cậy, điểm từng flow hay toàn bộ báo cáo từng alert. Đã kiểm tra trực tiếp danh sách thư mục Drive bàn giao: có đúng năm tài liệu được liệt kê trong [chỉ mục](handoff-original-index.md), không thấy log P0 từng seed, bảng kết quả chi tiết, archive sensor hay checkpoint; cây Git bàn giao cũng không chứa các artifact đó. Dùng nguồn hợp lệ, ghi version/hash/split và tạo artifact ở thư mục riêng. Không đẩy raw data, pickle/model, file theo dòng, ID hay tài liệu riêng lên GitHub.

**Bước nhanh, không train hoặc tải data:** kiểm bản checkout và hai kết quả hay bị nhầm là còn dở:

```sh
git branch --show-current
git rev-parse HEAD
python - <<'PY'
import json
from pathlib import Path
p = Path("docs/results")
e = json.loads((p / "e1-cic-uncapped/runs.json").read_text())
r = e["runs"]
assert len(r) == 35 and len({(v["model"], v["seed"]) for v in r}) == 35
assert all(v["splits"]["test"]["evaluated_rows"] == 277776 for v in r)
assert sum(v["test"]["fpr"] > .01 for v in r) == 13
t = json.loads((p / "cicids-improved-transfer-full.json").read_text())
m = t["micro"]["all"]
assert t["coverage"] == "full" and len(t["days"]) == 10
assert (m["normal"] + m["attack"], m["fp"], m["fn"]) == (63195145, 20564, 3432520)
print("E1 CICIDS: 35/35. Chuyển nguồn: 10/10. Đã kiểm bảng lưu, chưa train lại.")
PY
```

**Bước demo CPU:** theo [cài đặt Python 3.12 và phụ thuộc Core](core-nsl-reproduce.md); dùng thư mục đích mới, dữ liệu NSL chính thức và hai CSV minh họa. Đặt `NSL_TRAIN`, `NSL_TEST` trỏ đến file thật và `RUN` trỏ đến thư mục làm việc riêng. [Runbook demo](demo-nsl-runbook.md) có lệnh tạo `mixed.csv` và `clear.csv` **sau train**; không lấy nhãn để chọn ngưỡng. Ví dụ:

```sh
python Framework/nsl_core.py train --train-file "$NSL_TRAIN" --test-file "$NSL_TEST" \
  --out "$RUN/bundle" --seed 42 --threads 2
# Tạo mixed.csv và clear.csv theo runbook trước khi chạy vòng lặp này.
for case in mixed clear; do
  python Framework/nsl_core.py detect-and-explain --bundle "$RUN/bundle" \
    --input-csv "$RUN/$case.csv" --out-json "$RUN/$case.json" \
    --out-html "$RUN/$case.html" --max-explained 2
done
```

Kỳ vọng: mixed **4 dòng → 2 alert có giải thích**; clear **2 dòng → 0 alert, không gọi tầng 2**. Nếu muốn minh họa cờ review, train **bundle mới** với `--review-fraction 0.10`, không gắn cutoff cũ vào model mới. Với CICIDS, dùng [hai lệnh train/detect riêng](core-cicids-reproduce.md) cho `Framework/cic_core.py`: train từ 8 file, infer từ CSV 15 đặc trưng **chưa chuẩn hóa**; adapter từ chối nhãn/cột thừa. “Raw” ở đây không có nghĩa là đọc gói tin. Nếu Core train bị ngắt, có thể chạy lại đúng lệnh cùng tham số thêm `--resume`; resume chỉ ở ranh giới stage, không giữa epoch TabNet.

| Việc cần kiểm sâu hơn | Vào từ đâu |
|---|---|
| Nguồn → split → gate/nhãn | [NSL preprocessing](../Framework/NSL_preprossing.py), [CIC preprocessing](../CICIDS-2017/cicids_preprocessing.py), [SIMARGL sensor preprocessing](../RoEduNet-SIMARGL2021/simargl_preprocessing.py); [threshold](../Framework/threshold_audit.py), [Stage 2](../Framework/stage2.py), [runner hai tầng](../Framework/two_stage.py). |
| Tái lập E1/E2, không nạp nhầm dữ liệu | [E1 CLI/split/digests](e1-cic-uncapped.md), [E2 CLI và ngân sách](e2-matched-budget.md), [kiểm danh tính và resume](e1-e2-run-identity.md). Dùng một launcher/output. E1 lưu từng seed; E2 kiểm receipt gắn với dataset, code, seed, budget và hash artifact. Khi thiếu hoặc sai receipt, giữ nguyên lịch sử và chạy vào thư mục mới. Không ghi lại hash để hợp thức hóa artifact. |
| Tái lập E3–E6 | [Replay E3 và manifest](e3-native-vs-matched.md), [E4](e4-review-flag.md), [E5](e5-alert-explanations.md), [E6 nhiều seed](e6-real-neighbors.md). Stage 1 E6 artifacts và fingerprints ở `docs/results/e6-stage1-real-neighbors-{nsl,cicids}.json`; report verifier so hash với source. Một số phép replay khác cần checkpoint/phân bố nền/điểm dự đoán đúng bản cục bộ. Nếu thiếu: train lại từ nguồn tin cậy với recipe đã khóa; ghi nhận **lần chạy mới**, không nhận là cùng checkpoint. Khi cần khớp hash mã E6 Stage 2 đã công bố, dùng [`da49c13`](https://github.com/VietHann/xai-ids/tree/da49c13cd230eae747f2b463d8d7734b3d4eeb83). Checksum không thay chữ ký; không deserialize artifact không tin cậy. |
| Kiểm hồi quy phần mềm | Full suite hiện tại: **215 passed** trong 39,54 giây, 4 warning SciPy/TabNet. Đây là kiểm phần mềm, không phải điểm nghiên cứu. Core có resume ở ranh giới stage; chưa phục hồi được giữa epoch TabNet. |

## 4. Roadmap ưu tiên để nghiệm thu

| Thứ tự | Công việc tiếp theo | Bằng chứng để đóng việc |
|---|---|---|
| **1. Bàn giao demo dùng được** | Đã train, demo NSL/CICIDS, kiểm bundle chuyển thư mục, policy và đo detect/XAI trên local. Nếu tiếp nhận trên máy khác, tái chạy [local runtime](local-runtime.md). | Bằng chứng local đã ghi hash và cấu hình; một seed không thay đánh giá nhiều seed, chưa có SLA. |
| **2. Chốt phạm vi SIMARGL/P0** | Phạm vi năm đã chốt: SIMARGL2021 public-LABEL là nguồn cho 35 lượt E1; SIMARGL2022 báo riêng. Tìm log P0 từng seed; source sensor `ALERT` 2021 chưa xác nhận. | E1 đã có manifest và quyết định dữ liệu. Không đổi nhãn `LABEL` thành `ALERT`, không gộp SIMARGL2022. P0 chỉ khép nếu có log từng seed/provenance hoặc được ghi là không tái lập. |
| **3. Siết việc dùng artifact và kiểm chuyển capture** | E1 đủ 105/105 lượt tính toán; [bảng SIMARGL](simargl-public-e1-full.md) ghi rõ class support/giới hạn. Tiếp theo là E5/E6 theo seed/lớp, kiểm receipt E2 v2 ở downstream và protocol cho capture độc lập mới nếu có dữ liệu đủ lớp. | Không gọi split dòng SIMARGL là holdout capture. Không chấm lại mô hình trên test strict đã xem để chọn cấu hình; cần capture chưa xem, có Normal và Attack, nếu tuyên bố chuyển nguồn. |
| **4. Đóng phạm vi E5/E6 và bài kiểm chuyển nguồn mới nếu cần** | E5 đã có TreeSHAP Stage 1 toàn test theo lớp cho 5 seed trên ba nguồn; E6 Stage 1 fidelity/agreement/stability/runtime có trên NSL/CICIDS và SIMARGL public-LABEL. Phần tiếp theo: perturbation giữ cấu trúc, KernelSHAP/global TabNet, coverage explainer đầy đủ và cân nhắc Stage 2 SIMARGL nếu có schema/model phù hợp. Chốt FNR/tải review với nghiệm thu. Nếu điều chỉnh model từ thất bại đã thấy, khóa protocol trước và dùng capture ngoài **chưa xem**, đủ Normal và Attack. | Có support theo từng ô, MAE/độ ổn định/độ trễ và ca thất bại; không dùng lại 10 ngày 2018 đã xem làm test độc lập của model mới. Stage 2 SIMARGL/Core cần có protocol và artifact đủ bằng chứng; không gộp vào kết quả Stage 1 vừa chạy. |
| **5. Gói báo cáo và bảo vệ** | Ghép phương pháp, ma trận, kết quả dương/âm và demo. Tách P0 cũ, pilot, full row split, giữ ngày, chuyển nguồn, độ trung thành giải thích và test phần mềm. | Mỗi kết luận có link bằng chứng, commit, nguồn, mẫu số và giới hạn. Chỉ xét P7 khi các điều kiện bắt buộc đã chốt. |

**Giao việc cho agent kế tiếp:** bắt đầu từ mục 3. Báo việc đã chạy với nguồn, số dòng/seed, kết quả và link; nói rõ việc bị chặn và phần vẫn có thể tiếp tục. Lấy `main` làm mốc, không tự merge các thay đổi dở; chỉ công bố source, tests và số liệu tổng hợp. Không huấn luyện lại các bài đã hoàn tất chỉ vì tài liệu cũ còn nhắc checkpoint dở.
