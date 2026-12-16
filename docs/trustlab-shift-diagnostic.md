# Chẩn đoán độ lệch CICIDS2017 → TRUST Lab

**Ngày chạy: 17/12/2026.** Phân tích hậu kiểm này tìm hiểu vì sao phép chuyển nguồn Stage 1 đã báo FNR 99,6417%. Nó không huấn luyện mô hình mới và không thay đổi ngưỡng, danh sách đặc trưng hay kết quả transfer đã khóa.

## Protocol và kiểm tra tái lập

- Đọc archive `CICIDS2017_improved.zip` theo SHA-256 đã khóa trong model lock; kiểm đủ member CRC, số dòng và nhãn theo manifest.
- Nạp lại đúng LightGBM seed 42, 71 cây, bảy feature đã khóa và ngưỡng Friday validation **0,8671401323482899**. Archive TRUST Lab ở commit `c207488ba85804d74ff82413122e9762b7a4c529`; kiểm hash từng file và label/schema bằng preflight đã lưu.
- Tính PSI theo decile của source train, gộp các ranh giới trùng và dùng pseudocount 0,5. So sánh source Friday validation riêng giúp phân biệt độ lệch đã có trong nguồn với thay đổi khi chuyển sang TRUST Lab.
- Chạy TreeSHAP `pred_contrib` trên mẫu đều ngẫu nhiên tối đa **5.000 dòng/category**, seed 42 (80.000 dòng tổng). SHAP được xác nhận cộng đúng raw margin; sai số tuyệt đối lớn nhất là **2,93×10⁻¹⁴**. Mẫu đóng góp được báo riêng, không thay metric full-population.
- Nhãn TRUST Lab chỉ dùng để nhóm metric theo lớp đã gắn sẵn trong 16 file; không dùng để fit, chọn model hoặc chọn ngưỡng. Row-level rates không phải khoảng tin cậy trên các session độc lập.

## Kết quả chính

Runner tái lập đúng counts của transfer đã công bố và Friday validation trong model lock:

| Tập | Support Attack | FNR | Support Normal | FPR |
|---|---:|---:|---:|---:|
| CICIDS2017 Friday validation | 254.946 | 62,6854% (159.814 FN) | 292.611 | 0,0161% (47 FP) |
| TRUST Lab, 16 session | 1.929.290 | **99,6417%** (1.922.377 FN) | 2.572.388 | 0,2168% (5.576 FP) |

Trên TRUST Lab, score trung vị của Attack là **0,00115**, của Benign **0,00046**; ngưỡng đã khóa là 0,86714. Phân vị 99 của score Attack chỉ **0,23359**. AUC 0,5951 ở receipt transfer cho thấy khả năng xếp hạng Attack/Benign cũng yếu; chỉ thay ngưỡng không được xem là giải pháp đã kiểm chứng.

Ngay trước khi đổi nguồn, source Friday validation đã bỏ sót gần hai phần ba Attack ở ngưỡng được chọn. Do đó FNR 99,64% không thể quy hoàn toàn cho TRUST Lab; vấn đề nhạy cảm với ngày/phân phối đã xuất hiện trong đánh giá nguồn.

### Kiểm tra hồi tưởng trade-off threshold và khả năng xếp hạng

Sau khi tái lập điểm số với model/cutoff đóng băng, mình dùng nhãn target chỉ để
tính operating frontier hậu kiểm. Bảng dưới trả lời câu hỏi “nếu cho phép FPR
target tối đa X thì recall cao nhất quan sát được là bao nhiêu?”; các threshold
này không được dùng để fit/chọn cấu hình hoặc đề xuất deploy. Vì dữ liệu có
session đơn lớp và các flow trong session tương quan, đây là số đếm mô tả trên
target, không phải ước lượng độc lập theo dòng.

| FPR target tối đa | Cutoff hồi tưởng | FPR thực tế | Attack recall tối đa | FNR còn lại | TP / FP |
|---:|---:|---:|---:|---:|---:|
| 0,1% | 0,97296 | 0,0415% | 0,2975% | 99,7025% | 5.739 / 1.067 |
| 1% | 0,35075 | 0,9041% | 0,7749% | 99,2251% | 14.950 / 23.256 |
| 5% | 0,10116 | 4,9957% | 1,4282% | 98,5718% | 27.555 / 128.510 |
| 10% | 0,03316 | 9,9929% | 13,1928% | 86,8072% | 254.528 / 257.055 |

Điều này cho thấy hạ cutoff không đủ khắc phục transfer: ngay cả frontier dùng
nhãn target hồi tưởng cũng chỉ bắt được **0,775% Attack ở mức FPR 1%** và
**13,19% ở FPR 10%**. Vì đây là frontier tính trên cùng target đã chấm nên
không được xem là kết quả xác nhận mới hoặc cutoff có thể triển khai. JSON mới
ghi đầy đủ các điểm và provenance [ở đây](results/trustlab-shift-diagnostic-v2-20261217.json);
JSON gốc giữ nguyên ở [receipt trước đó](results/trustlab-shift-diagnostic-20261217.json).

## Độ lệch feature quan sát được

PSI Attack target so với source-train Attack cao nhất ở các thống kê packet length hai chiều:

| Feature | PSI | Median source train → target Attack |
|---|---:|---:|
| Bwd Packet Length Max | 9,507 | 4.344 → 85 byte |
| Packet Length Max | 9,041 | 4.344 → 100 byte |
| Bwd Packet Length Mean | 8,632 | 1.656,4 → 74 byte |
| Packet Length Mean | 8,381 | 794,9 → 77 byte |
| Total Length of Bwd Packet | 3,990 | 11.595 → 104 byte |
| Packet Length Std | 2,938 | 1.498,4 → 9,9 byte |
| Total Length of Fwd Packet | 1,508 | 332 → 133 byte |

Các PSI này là khoảng cách mô tả theo bin tham chiếu đã nêu, không phải kiểm định giả thuyết hoặc ngưỡng phổ quát. Source Friday Attack cũng lệch rõ so với source train, đặc biệt `Total Length of Fwd Packet` (PSI 7,200; median 332 → 0), trong khi source Benign Friday khá gần source-train Benign (mọi PSI ≤0,006). Điều này phù hợp với FNR validation cao trước khi chuyển nguồn.

TreeSHAP trên mẫu TRUST cho thấy các đóng góp signed trung bình đối với nhóm Attack bị bỏ sót có xu hướng âm ở `Packet Length Std` (−0,432 raw-margin), `Total Length of Bwd Packet` (−0,401) và `Bwd Packet Length Mean` (−0,301), tính trung bình đều theo 15 họ Attack. Đây là mô tả các quy tắc của model trên các feature đã thấy; không khẳng định các feature là nguyên nhân mạng lưới hoặc nguyên nhân nhân quả của lỗi.

Theo họ tấn công, tỷ lệ bỏ sót thấp nhất là PortScan **95,8872%** và WebBased **98,5190%**; 13/15 họ còn lại có FNR từ 99,8774% tới 100%. Xem bảng counts đầy đủ trong [receipt JSON](results/trustlab-shift-diagnostic-20261217.json).

## Diễn giải và giới hạn

Kết quả hỗ trợ một diễn giải hẹp: mô hình nguồn đã có độ nhạy yếu trên Friday validation; ở TRUST Lab, các feature packet-size của Attack khác mạnh phân phối source-train và TreeSHAP cho thấy một số feature thường kéo raw margin của mẫu bị bỏ sót xuống. Đây là chẩn đoán phù hợp với feature/domain shift, nhưng **không chứng minh nguyên nhân**: các lớp, bối cảnh capture và cách trích xuất cũng khác, full schema không được xác nhận tương đương, và PSI/SHAP không phải phép can thiệp. TRUST Lab dùng các CSV session đơn lớp; hàng trong cùng session có tương quan. Không điều chỉnh mô hình/ngưỡng từ những thống kê này.

TRUST Lab được phát hành theo session đơn lớp và dùng CICFlowMeter 4.0; xem [bài báo dữ liệu](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1803271/full), [repository ở commit đã pin](https://github.com/trustlabupct/trustlab_dataset/tree/c207488ba85804d74ff82413122e9762b7a4c529) và [DOI metadata](https://doi.org/10.82432/10317/21203). Phép transfer hiện tại chỉ dùng bảy measurement chung từ CICIDS2017 improved; đây không phải đánh giá checkpoint E1 15 cột, Stage 2 hay live IDS.

## Tái lập

```sh
scripts/local.sh run python Framework/trustlab_shift_diagnostic.py \
  --archive /data/CICIDS2017_improved.zip \
  --bundle /work/trustlab-transfer-20261216/frozen \
  --freeze-sha256 6a2c6886dd64c4d112a45fb7b39dab98c7a4c9b0615b446aca6bbfc448d0093f \
  --preflight /workspace/docs/results/trustlab-dataset-preflight-20261216.json \
  --data-root /data/trustlab-2026/repo \
  --reference-score /workspace/docs/results/trustlab-transfer-20261216.json \
  --out /work/trustlab-shift-diagnostic-20261217/diagnostic.json
```

JSON kết quả phiên bản 2 có hash archive/bundle/preflight/code, xác minh counts với receipt transfer, PSI/quantiles, score distribution theo lớp, SHAP theo mẫu và sai số additivity, cùng operating frontier hậu kiểm; phiên bản đầu vẫn được giữ nguyên. Source archive, target files và model bundle không được chép vào Git.
