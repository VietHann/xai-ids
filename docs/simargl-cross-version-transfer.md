# SIMARGL2021 → SIMARGL2022: phép chuyển phiên bản sensor

**Kết quả bổ sung, hậu kiểm, không thuộc mẫu số E1 chính.** SIMARGL2021
public v1 `LABEL` tiếp tục là nguồn chính; SIMARGL2022 v1 `ALERT` được báo
riêng. Dữ liệu và nhãn SIMARGL2022 đã được dùng trong các phép E1/Core trước
đây của repo, nên phép này không phải holdout confirmatory.

## Giao thức

Mình dùng bundle Core Stage 1 LightGBM đã train trên SIMARGL2021 public v1
`LABEL` (train trên part 1–2; chọn threshold trên validation part 3). Threshold
đóng băng là **0,003195979440720362**, theo ngân sách FPR validation 1%. Model,
MaxAbs scaler và OneHotEncoder được nạp nguyên trạng; không fit preprocessing,
model hoặc threshold trên dữ liệu 2022. Malware 571 dòng được giữ trong phép
binary transfer và tính là Attack.

Runner kiểm SHA-256 archive, checksum/kích thước/CRC từng thành viên, số dòng,
nhãn `ALERT`, schema feature, hash bundle và thứ tự lớp trước và trong lúc chấm.
20 CSV được đọc theo khối 250.000 dòng. 287 giá trị `PROTOCOL_MAP` ngoài
vocabulary 2021 được encoder nguồn xử lý theo `handle_unknown=ignore` và được
đếm riêng. Chỉ receipt aggregate được giữ; không lưu dữ liệu hoặc score từng
dòng vào repo.

## Kết quả

| Phạm vi | Hỗ trợ | Kết quả tại threshold nguồn |
|---|---:|---:|
| Toàn archive, mọi publisher row | 30.148.258 | FPR **29,27%**; FNR **60,64%**; Recall **39,36%**; ROC-AUC **0,6840** |
| Normal (`ALERT=None`) | 19.552.134 | 5.723.690 false alarms; FPR **29,27%** |
| Denial of Service | 6.425.161 | 0 phát hiện; FNR **100%** |
| Port Scanning | 4.170.392 | 4.170.314 phát hiện; Recall **99,998%** |
| Malware | 571 | 17 phát hiện; Recall **2,98%** |

| Capture day | Rows | FPR | FNR | ROC-AUC |
|---|---:|---:|---:|---:|
| 2022-03-15 | 3.026.256 | 24,35% | 2,99% | 0,9849 |
| 2022-03-16 | 3.227.278 | 31,38% | 1,37% | 0,9909 |
| 2022-03-17 | 5.789.184 | 27,16% | 99,99% | 0,4886 |
| 2022-03-18 | 12.162.592 | 28,61% | 99,99% | 0,4817 |
| 2022-03-19 | 3.424.675 | 35,27% | 73,57% | 0,5930 |
| 2022-03-20 | 2.517.702 | 38,31% | 80,37% | 0,5333 |
| 2022-03-25 (Malware only) | 571 | — | 97,02% | — |

Kết quả cho thấy threshold và model nguồn không chuyển ổn định sang sensor v1
2022: toàn bộ DoS bị bỏ sót, trong khi Port Scanning gần như được phát hiện
hết nhưng báo giả trên gần ba phần mười Normal. Khác biệt theo ngày và nhóm
tấn công lớn; phép đo này không xác định được nguyên nhân là sensor shift,
đặc trưng, cách gán nhãn hay tương tác giữa chúng. Metrics là **row-weighted**:
publisher rows có vector lặp hoặc nhãn mâu thuẫn không phải quan sát độc lập,
vì vậy không diễn giải như khoảng tin cậy hoặc tỷ lệ capture/session độc lập.

## Tái lập và giới hạn

- [Protocol đã khóa](simargl-cross-version-transfer-protocol.md)
- [Aggregate JSON và receipt hash-bound](results/simargl-cross-version-transfer-20261219.json)
- [Runner](../Framework/simargl_cross_version_transfer.py)
- [SIMARGL2022 source inventory](results/simargl2022-sensor-inventory.json)

Chạy trong Colab CPU, Python 3.12.3, với các phiên bản đã lưu trong bundle:
NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.5.2, SciPy 1.16.3, LightGBM
4.7.0 và joblib 1.5.3. Target archive SHA-256 là
`de5be9bf4f830472b829fc506769c14acc669c3d8a3e320e07f0363e5fc33a1a`; inventory
SHA-256 là `8963e2dd67beac1fb76caa50bc487ceb1ec50f7244cdff3c0b4d3fd49200a8fd`.
Runner, model, manifest và toàn bộ 20 thành viên target đều được hash-bound
trong JSON receipt.

Đây chỉ là phép chuyển **binary Stage 1** hậu kiểm trên sensor phiên bản khác.
Nó không bổ sung vào 105 lượt E1, không xác nhận holdout capture độc lập, không
đánh giá Stage 2/XAI/SOC, và không phải SLA hay kết quả production.
