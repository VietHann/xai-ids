# E7: CICIDS-2017 với 15 nhãn chi tiết (P7, tùy chọn)

Written for: người tiếp quản repo và người hướng dẫn đọc kết quả E7.

**Trạng thái:** đã chạy xong 5 seed (42–46) với giao thức `e7-fine15-v1`. Đây là phép kiểm bổ sung, không thuộc mẫu số E1–E6 và không thay bảng 7 nhóm.

## Giao thức (khóa trước khi chạy)

- Cùng 8 CSV CICIDS-2017, cùng 15 đặc trưng `top` và cùng bước làm sạch của baseline 7 nhóm (bỏ dòng không hữu hạn, bỏ trùng lặp chính xác).
- 15 nhãn gốc được giữ riêng: `Web Attack` tách thành Brute Force, XSS, Sql Injection. Các nhãn DoS và DDoS giữ nguyên.
- Chia dữ liệu theo dòng, phân tầng, 60/10/30 (train/validation/test, tính trên tổng số dòng sau làm sạch), cùng seed. MaxAbs fit trên train. Không oversampling.
- Mô hình: LightGBM đa lớp, cấu hình giống baseline E1/P0 (`class_weight=balanced`, `n_estimators=1000`, early stopping trên validation multi_logloss, patience 50).
- Không dò ngưỡng. Tập test chỉ được chấm một lần cho mỗi seed.
- Mã: [Framework/e7_fine_cicids.py](../Framework/e7_fine_cicids.py). Test ánh xạ nhãn: [tests/test_e7_fine_cicids.py](../tests/test_e7_fine_cicids.py).

## Số dòng

| Mục | Số |
|---|---|
| Dòng thô | 2.830.743 |
| Trùng lặp chính xác bị bỏ | 1.904.812 |
| Dòng còn lại | 925.931 |
| Dòng còn lại của baseline 7 nhóm | 925.918 |

Lệch 13 dòng so với baseline 7 nhóm. Phần lệch do bước làm sạch dùng cùng logic nhưng chạy lại, mình chưa truy được nguyên nhân cụ thể. Không ảnh hưởng kết luận vì nhãn 15 lớp khác với 7 lớp.

Support mỗi lớp trong tập test (lặp lại giống nhau qua các seed): Heartbleed 3, Infiltration 11, Web Attack XSS 10, Web Attack Sql Injection 5, DoS slowloris 26, Web Attack Brute Force 27.

## Kết quả (test, trung bình ± SD qua 5 seed)

Macro-F1 = **0,8245 ± 0,0340**. Chi tiết theo seed: 0,7918 / 0,8631 / 0,7898 / 0,8536 / 0,8243.

| Lớp | Support test | FNR | F1 |
|---|---|---|---|
| BENIGN | 254.587 | 0,0018 ± 0,0004 | 0,9990 ± 0,0002 |
| DoS Hulk | 20.120 | 0,0003 ± 0,0001 | 0,9997 ± 0,0001 |
| DoS GoldenEye | 1.680 | 0,0019 ± 0,0011 | 0,9976 ± 0,0009 |
| DoS slowloris | 26 | 0,2154 ± 0,0926 | 0,6949 ± 0,0783 |
| DoS Slowhttptest | 61 | 0,1180 ± 0,0863 | 0,8285 ± 0,0385 |
| DDoS | 131 | 0,0305 ± 0,0171 | 0,7658 ± 0,2048 |
| PortScan | 671 | 0,0122 ± 0,0058 | 0,8128 ± 0,0054 |
| FTP-Patator | 171 | 0,0035 ± 0,0032 | 0,9930 ± 0,0016 |
| SSH-Patator | 41 | 0,0244 ± 0,0172 | 0,9483 ± 0,0233 |
| Bot | 236 | 0,0322 ± 0,0149 | 0,9404 ± 0,0092 |
| Web Attack Brute Force | 27 | 0,1704 ± 0,0331 | 0,8027 ± 0,0848 |
| Web Attack XSS | 10 | 0,4800 ± 0,1643 | 0,4490 ± 0,1550 |
| Web Attack Sql Injection | 5 | 0,4400 ± 0,3578 | 0,3678 ± 0,2056 |
| Infiltration | 11 | 0,0909 ± 0,0643 | 0,7969 ± 0,1117 |
| Heartbleed | 3 | 0,0000 ± 0,0000 | 0,9714 ± 0,0639 |

Receipt: [docs/results/e7-fine15-cicids-20261221.json](results/e7-fine15-cicids-20261221.json) và [docs/results/e7-fine15-cicids-per-class-20261221.csv](results/e7-fine15-cicids-per-class-20261221.csv).

## Đối chiếu với bài [B] (XI2S-IDS)

Số của [B] lấy từ tóm tắt đã kiểm trong [source-literature-audit.md](source-literature-audit.md), chưa đối chiếu từng ô của bảng gốc.

| Lớp | FNR [B] hai tầng / một tầng | FNR repo (E7, LightGBM) |
|---|---|---|
| Heartbleed | 20% / 100% | 0% (3 mẫu test) |
| Infiltration | 33,33% / 100% | 9,09% (11 mẫu test) |
| Web Attack SQL injection | 100% / 100% | 44% (5 mẫu test) |

## Giới hạn, đọc trước khi trích dẫn

- Support rất nhỏ: Heartbleed 3, SQL injection 5, XSS 10, Infiltration 11. Một mẫu lệch đổi FNR lớn. Các số trên chỉ là mô tả, không đủ để kết luận lớp nào khá hơn.
- Heartbleed chỉ có 11 dòng trong toàn bộ dữ liệu. Với 3 dòng test, FNR 0% không có ý nghĩa thống kê.
- Chia theo dòng, không theo ngày hay capture. Các mẫu tấn công cùng phiên có thể nằm cả trong train và test, nên số liệu có thể lạc quan (cùng vấn đề đã nêu cho E2/E3).
- Không so trực tiếp với [B]: [B] dùng split khác, mô hình hai tầng khác và bảng gốc chưa đối chiếu từng ô.
- Không có holdout độc lập. E7 không thay đổi kết luận RQ1–RQ5.
