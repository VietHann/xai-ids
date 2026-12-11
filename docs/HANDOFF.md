# XAI-IDS | Bàn giao cho người tiếp quản

**Chốt bằng chứng ngày 11/12/2026.** Tiếp tục trên **`e2-matched-budget`** của `VietHann/xai-ids`. Mốc kết quả ngay trước tài liệu này: [`e9384b6`](https://github.com/VietHann/xai-ids/tree/e9384b6cfdaa152af2e14b67bd7d0023f39ba3cc). Tại lúc chốt, [`main`](https://github.com/VietHann/xai-ids/tree/1fdba48f7c976d9aa14cf6eeefcb07fc534528a1) vẫn ở P3. Không cần tạo nhánh mới, gộp các nhánh lịch sử hay sửa kiến trúc để tiếp quản.

**Có thể demo ngay:** trên CPU, từ CSV đặc trưng chưa gắn nhãn đến quyết định của hai tầng, cờ ưu tiên xem lại và giải thích JSON/HTML cho NSL-KDD hoặc CICIDS2017. **Chưa đủ căn cứ nghiệm thu cả đề án hoặc triển khai thực tế:** chưa xác minh đúng nguồn sensor SIMARGL; khả năng phát hiện trên nguồn mới và độ trung thành của giải thích còn hạn chế. **Việc đầu tiên:** chạy lại demo NSL trên môi trường sạch và ghi biên bản; song song kiểm tra nguồn SIMARGL. Hai việc **đã xong**, không đưa trở lại hàng đợi: E1 CICIDS2017 **35/35 lượt không cắt dòng**, và chuyển nguồn CICIDS2017 improved → 2018 improved **10/10 ngày đã chấm mô hình**, không chỉ kiểm file đầu vào. Không còn checkpoint dở nào cần nối cho hai phép này.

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
| **P4/E1: chọn tầng 1** | [Pilot 105 lượt có giới hạn dòng](e1-stage1-pilot.md). Hai ma trận đầy đủ riêng: [35/35 NSL](e1-nsl-full.md) và [35/35 CICIDS2017](e1-cic-uncapped.md). Mỗi ma trận 7 mô hình × seed 42–46; MLP/DNN tối đa 30 epoch, patience 5. | **70/105** lượt ở phạm vi dữ liệu đầy đủ của ma trận chính. Còn 35 lượt trên đúng nguồn SIMARGL được chấp nhận; không cộng pilot hoặc bài kiểm chuyển nguồn vào số này. |
| **P4/E2: dạng tấn công, oracle** | [40/40 lượt](e2-matched-results.md): NSL + CICIDS × 5 seed × (TabNet không resample, SMOTE, k-Means SMOTE, LightGBM attack-only). Macro-F1 test của TabNet+k-Means / LightGBM: NSL **0,5882 / 0,7000**; CICIDS **0,6676 / 0,9815**. NSL U2R có 67 mẫu: recall tương ứng **56,72% / 46,27%**. | So ngân sách cập nhật gần bằng nhau, không phải mọi lượt đều bằng số bước. Có fallback sang SMOTE theo lớp/seed và giá trị phân số trong one-hot tổng hợp; báo phương pháp thực sự đã dùng. CICIDS chia dòng. Không suy ra hiệu năng toàn hệ hoặc đổi kiến trúc từ bảng E2. |
| **P4/E3: toàn hệ hai tầng** | [40 tổ hợp bộ/hệ/seed theo ngân sách](e3-matched-results.md); [replay hai chính sách](e3-native-vs-matched.md) cho 160 hàng chỉ số (2 split × 2 chính sách), không phải 160 lần train. Trên CICIDS, macro-F1 hai tầng với LightGBM tầng 2 / LightGBM một tầng: **0,9095 / 0,8929** mặc định, **0,6000 / 0,6447** theo ngân sách. Hai tầng với TabNet+k-Means thấp hơn LightGBM một tầng ở cả hai chính sách. | Một tầng mặc định lấy argmax, không đồng nhất với cổng hai tầng ngưỡng 0,5. Không chọn chính sách từ test. Chưa chứng minh nhận dạng dạng tấn công trên capture độc lập. |
| **P4/E4: ngưỡng và ưu tiên review** | [Quét ngưỡng](p4-threshold-audit.md), [5 seed và 3 mức tải](e4-review-flag.md). Mục tiêu review 10% trên validation: ở CICIDS trung bình gắn cờ 10,27% alert test, thu hồi 57,69% báo giả; ở NSL phải xem 29,52% alert, chỉ 9,62% số được gắn cờ là báo giả. [Đã tích hợp vào Core](core-review-policy.md); bật/tắt trên cùng model không đổi quyết định. | Cờ là gợi ý xem lại khi xác suất cao nhất của các lớp Attack thấp; không phải xác suất “đây là báo giả”. Không có cutoff chung hoặc tải review đã cam kết trên nguồn mới. |
| **P5/E5: từng cảnh báo** | Seed 42: đủ 3 phương pháp cho **11.392/11.392** cảnh báo trên 22.544 dòng [NSL](e5-nsl-full.md), **25.827/25.827** trên 277.776 dòng [CICIDS](e5-cicids-full.md). Có [LIME tầng 1 NSL](nsl-stage1-lime.md), [KernelSHAP tầng 2 trên 8 cảnh báo NSL](nsl-stage2-kernelshap.md) và [TreeSHAP tầng 1 SIMARGL public](simargl-stage1-xai.md) ở phạm vi thử nghiệm. | Đủ số cảnh báo của một seed không đồng nghĩa giải thích đúng, đủ mọi seed/lớp/nguồn hoặc đạt SLA. Thiếu SHAP toàn cục theo lớp và phạm vi đã xác nhận cho các phép mở rộng. |
| **P6/E6: chất lượng XAI** | [Pilot NSL](e6-explanation-quality.md), [pilot CICIDS](e6-cicids-pilot.md); [kiểm LIME tầng 2 trên hàng xóm thật](e6-real-neighbors.md): 30 + 42 alert, 5 seed model × 3 seed LIME, giữ cổng seed 42. MAE LIME chuẩn so với dự đoán hằng tại alert: **0,407 / 0,308** NSL; **0,453 / 0,139** CICIDS. Có support theo nhãn, phép kiểm trùng vector và độ nhạy. | Trung bình từng seed của LIME chuẩn kém đối chứng ở cả hai bộ, không phải mọi alert/lớp đều kém. Hàng xóm validation có thể dùng lại và validation đã dùng để chọn model. Chưa đánh giá tương đương cho SIMARGL và đủ cả hai tầng. Không diễn giải attribution như nguyên nhân. |
| **Core và P7/P8** | [Core NSL](core-nsl-reproduce.md), [Core CICIDS](core-cicids-reproduce.md): train từ nguồn, khóa schema/transform/model/ngưỡng, detect-and-explain CSV không nhãn ra JSON/HTML trên CPU. Bundle cũ không cấu hình review vẫn dùng được. | Chưa có Core raw SIMARGL hoặc tích hợp live; cần xác nhận độc lập trên máy nghiệm thu. Báo cáo/bảo vệ chưa được ký nghiệm thu. CICIDS 15 nhãn, UNSW-NB15 là **tùy chọn**; dashboard và diễn giải sinh bởi LLM không phải điều kiện để chốt phần chính. |

### Đọc đúng bốn loại bằng chứng dữ liệu

- **NSL-KDD chính thức:** 113.375 train / 12.598 validation / 22.544 test. LightGBM seed 42 có FPR validation **0,995%** nhưng test **8,44%**, FNR **17,62%**; cả 35 lượt E1 đều vượt 1% FPR test. Giữ `KDDTest+` nguyên, không cho trường difficulty hoặc nhãn vào đặc trưng.
- **CICIDS2017 gốc, chia dòng:** 8 CSV; còn 925.918 dòng sau lọc và bỏ trùng (555.550 / 92.592 / 277.776). E1 đủ 35 lượt, cả 35 đạt FPR ≤ 1% trên validation nhưng **13/35** vượt trên test. LightGBM có FNR validation trung bình thấp nhất: test FPR **1,0281%**, FNR **0,0078%**; RF **0,9863% / 0,0155%**. Có 7.352 dòng test khớp vector 15 đặc trưng đã thấy ở train. [Từng seed, counts, ngưỡng, thời gian](results/e1-cic-uncapped/runs.json) · [mean và SD](results/e1-cic-uncapped/summary.csv). Với [12 lượt giữ ngày](cicids-day-baselines.md), LightGBM có FPR dưới 1% trên cả bốn fold nhưng FNR **77,6% đến gần 100%**. Hai thiết kế không thay được nhau.
- **CICIDS2017 improved → CICIDS2018 improved:** phép kiểm bổ sung **chỉ tầng 1**, 7 đặc trưng, khác checkpoint 15 cột của E1. Seed 42, train 1.552.419 dòng thứ Hai–Năm 2017, hiệu chỉnh 547.557 dòng thứ Sáu; ngưỡng cố định `0.8671401323482899`. Attempted tính là Normal. **63.195.145 dòng, đủ 10/10 ngày**, đã kiểm CRC và support: **20.564 FP / 59.659.723 Normal (0,0345%)**, **3.432.520 FN / 3.535.422 Attack (97,0894%)**. Ba ngày không phát hiện bất kỳ dòng Attack nào. Nếu chỉ giữ vector chưa thấy ở 2017, FNR **97,1196%**. [Kết quả từng ngày và độ nhạy](cicids-improved-transfer-full.md) · [JSON tổng hợp](results/cicids-improved-transfer-full.json) · [runbook tái lập](cicids-improved-transfer-run.md). Không cần tải lại 2018 để tiếp quản hoặc dựng demo.
- **RoEduNet-SIMARGL2021:** loader bàn giao cần các file theo nhóm normal/dos/portscanning và cột `ALERT`; chưa xác minh được bản sensor đó. [Archive public đã kiểm](simargl-public-archive.md) có 4 CSV `LABEL`, **40.263.811 dòng**. [Baseline public theo thời gian](simargl-forward-stage1.md), lấy part 1–2 train, 3 validation, 4 test: test strict có 2.077 FP / 173.450 Normal và 30 FN / 39 Attack mới, **chỉ Port Scanning**. Nếu tính theo tần suất dòng nguồn của part 4, FPR **95,31%**. Đơn vị đếm quyết định cách diễn giải; không gộp/pilot thành 35 lượt full-sensor hoặc đo DoS giữ ngày từ 39 vector này. [Đối chiếu nguồn và schema](data-provenance-and-holdout.md).

## 3. Cách kiểm và chạy lại từ máy khác

Tất cả lệnh dưới đây chạy **từ gốc checkout**. Git có code, test, manifest và báo cáo tổng hợp; không có gói đủ ba dataset, checkpoint tin cậy, điểm từng flow hay toàn bộ báo cáo từng alert. Trong Drive đã rà soát 5 tài liệu, không xác nhận được bộ sensor hoặc log P0. Dùng nguồn hợp lệ, ghi version/hash/split và tạo artifact ở thư mục riêng. Không đẩy raw data, pickle/model, file theo dòng, ID hay tài liệu riêng lên GitHub.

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

Kỳ vọng: mixed **4 dòng → 2 alert có giải thích**; clear **2 dòng → 0 alert, không gọi tầng 2**. Nếu muốn minh họa cờ review, train **bundle mới** với `--review-fraction 0.10`, không gắn cutoff cũ vào model mới. Với CICIDS, dùng [hai lệnh train/detect riêng](core-cicids-reproduce.md) cho `Framework/cic_core.py`: train từ 8 file, infer từ CSV 15 đặc trưng **chưa chuẩn hóa**; adapter từ chối nhãn/cột thừa. “Raw” ở đây không có nghĩa là đọc gói tin. Core bị ngắt: kiểm log rồi dùng output trống mới; khác với chế độ resume của ma trận.

| Việc cần kiểm sâu hơn | Vào từ đâu |
|---|---|
| Nguồn → split → gate/nhãn | [NSL preprocessing](../Framework/NSL_preprossing.py), [CIC preprocessing](../CICIDS-2017/cicids_preprocessing.py), [SIMARGL sensor preprocessing](../RoEduNet-SIMARGL2021/simargl_preprocessing.py); [threshold](../Framework/threshold_audit.py), [Stage 2](../Framework/stage2.py), [runner hai tầng](../Framework/two_stage.py). |
| Tái lập E1/E2, không nạp nhầm dữ liệu | [E1 CLI/split/digests](e1-cic-uncapped.md), [E2 CLI và ngân sách](e2-matched-budget.md), [kiểm danh tính và resume](e1-e2-run-identity.md). Dùng một launcher/output. E1 lưu từng seed; E2 kiểm receipt gắn với dataset, code, seed, budget và hash artifact. Khi thiếu hoặc sai receipt, giữ nguyên lịch sử và chạy vào thư mục mới. Không ghi lại hash để hợp thức hóa artifact. |
| Tái lập E3–E6 | [Replay E3 và manifest](e3-native-vs-matched.md), [E4](e4-review-flag.md), [E5](e5-alert-explanations.md), [E6 nhiều seed](e6-real-neighbors.md). Một số phép replay cần checkpoint/phân bố nền/điểm dự đoán đúng bản cục bộ. Nếu thiếu: train lại từ nguồn tin cậy với recipe đã khóa; ghi nhận **lần chạy mới**, không nhận là cùng checkpoint. Khi cần khớp hash mã E6 đã công bố, dùng [`da49c13`](https://github.com/VietHann/xai-ids/tree/da49c13cd230eae747f2b463d8d7734b3d4eeb83). Checksum không thay chữ ký; không deserialize artifact không tin cậy. |
| Kiểm hồi quy phần mềm | Trong môi trường đủ phụ thuộc: `python -m pytest -q tests/test_matrix_identity.py tests/test_core_review_policy.py`, sau đó `python -m pytest -q`. Mốc tích hợp trước đó ghi nhận **159 test đạt**. Đây là kết quả lịch sử của code, không phải điểm nghiên cứu hoặc lời khẳng định đã chạy lại trên máy mới. |

## 4. Roadmap ưu tiên để nghiệm thu

| Thứ tự | Công việc tiếp theo | Bằng chứng để đóng việc |
|---|---|---|
| **1. Bàn giao demo dùng được** | Người tiếp nhận tự chạy NSL từ đầu, sau đó CICIDS Core trên máy sạch. Ghi commit, phiên bản thư viện, CPU/luồng, hash đầu vào, seed, thời gian train/detect/XAI và kết quả mixed/clear. Thử bundle di chuyển và cờ review bật/tắt trên cùng model; không nhầm thử chức năng với đo chất lượng. | Biên bản tái lập không cần checkpoint cũ; JSON/HTML cho ca có/không alert, lớp dự đoán, ID và ngưỡng nhất quán. Khi chưa có SLA, chỉ mô tả thời gian đo được. |
| **2. Chốt nguồn SIMARGL và tình trạng P0** | Đối chiếu bản sensor với mô tả gốc: version/URL, checksum, file theo capture, cột `ALERT`, taxonomy, cách chia. Tìm log P0 từng seed cùng cấu hình. Nếu không có sensor, đề xuất protocol riêng cho `public-LABEL`: khóa nhãn, đơn vị đánh giá, split theo thời gian, xử lý trùng và lớp vắng trước khi train. Chốt bằng văn bản bản nào được chấp nhận; đừng yêu cầu người dùng tìm lại tài liệu đã có. | Có manifest + quyết định về dataset/phạm vi. Nếu chưa có, ghi “không tái lập được P0/bản sensor”; vẫn tiến hành demo và các mục độc lập, không đổi nhãn bản public thành bản bàn giao. |
| **3. Hoàn tất E1 cho nguồn được chấp nhận; siết việc dùng artifact** | Nếu đủ dữ liệu: 7 mô hình × 5 seed, không cap dòng cho kết quả chính, ghi class support, cutoff, FPR/FNR, AP/AUC, thời gian và fallback. Nếu nguồn thay thế chỉ có một lớp Attack trên holdout, báo rõ phần không thể đánh giá. Trong E3–E6, bổ sung kiểm receipt E2 v2 trước khi nạp model; giữ quy trình đọc bộ lịch sử tin cậy riêng. | Bảng dữ liệu thứ ba có provenance hoặc giới hạn đã được duyệt. Regression đổi dataset/seed/checkpoint phải bị từ chối; một ca hợp lệ chạy end-to-end. Không yêu cầu chạy lại 70 lượt E1 đã xong. |
| **4. Đóng phạm vi E5/E6 và bài kiểm chuyển nguồn mới nếu cần** | Lập bảng phủ theo bộ, tầng, lớp thật/lớp dự đoán, seed, alert thật/báo giả; bổ sung SHAP toàn cục theo lớp, fidelity/agreement/stability với đối chứng và perturbation hợp lệ, thời gian detect và XAI riêng. Thống nhất FNR/tải xem lại chấp nhận được. Nếu điều chỉnh model từ các thất bại đã thấy, đăng ký giao thức trước và dùng capture ngoài **chưa xem**, đủ Normal và Attack. | Có support theo từng ô, MAE/độ ổn định/độ trễ và ca thất bại; không dùng lại 10 ngày 2018 đã xem làm test độc lập của model mới. Mở rộng SIMARGL tầng 2/Core chỉ khi phạm vi được xác nhận. |
| **5. Gói báo cáo và bảo vệ** | Ghép phương pháp, ma trận, kết quả dương/âm và demo. Tách P0 cũ, pilot, full row split, giữ ngày, chuyển nguồn, độ trung thành giải thích và test phần mềm. | Mỗi kết luận có link bằng chứng, commit, nguồn, mẫu số và giới hạn. Chỉ xét P7 khi các điều kiện bắt buộc đã chốt. |

**Giao việc cho agent kế tiếp:** bắt đầu từ mục 3. Báo việc đã chạy với nguồn, số dòng/seed, kết quả và link; nói rõ việc bị chặn và phần vẫn có thể tiếp tục. Giữ một nhánh làm việc, không merge `main`; chỉ công bố source, tests và số liệu tổng hợp. Không huấn luyện lại các bài đã hoàn tất chỉ vì tài liệu cũ còn nhắc checkpoint dở.
