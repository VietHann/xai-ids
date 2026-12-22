# Chạy lại E1–E6 trên Colab, 22/12/2026

## Cách chạy

- Mã: commit `98ca5b3`. Môi trường: Python 3.12.3, torch 2.14.1 bản CPU, Linux 6.6.159+, glibc 2.39; phiên bản đầy đủ trong [pip-freeze.txt](colab-full-replay-20261222/pip-freeze.txt). Mọi bước dùng `--threads 2` và chạy trên CPU.
- Lệnh: `scripts/run_study.py` cho E1–E6, với dữ liệu đã tiền xử lý và bundle Core làm đầu vào.
- Lượt chạy được chia trên hai máy Colab có cùng môi trường:

| Máy | Phần đã chạy |
|---|---|
| CPU RAM cao | E1; E5 NSL-KDD và CICIDS-2017; E5 SIMARGL seed 42–43 |
| T4 RAM cao (chỉ dùng CPU) | E2, E3, E4, E6; E5 SIMARGL seed 44–46 |

- Kết quả máy thứ hai được chép sang máy thứ nhất, đối chiếu SHA-256, rồi chạy lại lệnh đầy đủ. Lượt cuối dùng lại 55 report đã kiểm receipt và chạy 5 lệnh còn lại.

## Kết quả

- Mã thoát 0. Báo cáo tự động kiểm 205 file, không thiếu bộ dữ liệu nào ở E1–E6.
- 3.475 file tải về khớp SHA-256.
- Bảng tổng hợp: [report.md](colab-full-replay-20261222/report.md) và các CSV cùng thư mục.

## Đối chiếu với lượt Colab 20/12/2026

| Phần | Kết quả |
|---|---|
| E2, E3, E4 | Trùng từng ô trong bảng tổng hợp |
| E5 | Chỉ khác thời gian chạy |
| E1 | LightGBM trùng. Random Forest và KNN trùng FPR, FNR, F1, chỉ lệch nhỏ ở AUC/AP. SVM, AdaBoost, MLP, DNN khác |
| E6 Stage 2 | Khác, do `run_study` đã được sửa để dùng đúng cấu hình công bố (gate từ Core seed 42, 30 anchor mỗi lớp) |

## Đối chiếu với số đã công bố

| Phần | Kết quả |
|---|---|
| E1 | LightGBM trùng. Một số mô hình khác lệch; lớn nhất là DNN trên SIMARGL (FNR test 2,16% công bố, 5,39% lượt này). Số công bố của E1 giữ nguyên |
| E5 NSL-KDD, CICIDS-2017 | Số cảnh báo, số được giải thích và phân bố lớp dự đoán trùng ở cả 10 seed |
| E5 SIMARGL grouped-vector | 196.207 cảnh báo, FPR, FNR và LIME R² trùng |
| E6 | Stage 1 của ba bộ trùng. Stage 2 chỉ lệch dưới 3×10⁻⁶, ngoài số đếm cảnh báo số học `LinAlgWarning` |
| E2, E3, E4 phần LightGBM | Trùng |
| E2, E3, E4 phần TabNet | **Lệch**, xem mục dưới |

## Vì sao đổi số TabNet của E2–E4

Số công bố trước đây chạy ngày 09/12/2026. Ba phép kiểm trên máy local (Docker, x86_64, 2 CPU, image `xai-ids:core`), đều với TabNet không resample, seed 42:

| Lượt | Macro-F1 val / test |
|---|---|
| CICIDS-2017, mã hiện tại, máy local | 0,842515 / 0,802372 |
| CICIDS-2017, mã hiện tại, Colab | 0,842515 / 0,802372 |
| CICIDS-2017, **mã ngày 09/12** (commit `081879b`), máy local | 0,842515 / 0,802372 |
| NSL-KDD, mã hiện tại, máy local | 0,742001 / 0,576807 |
| NSL-KDD, mã hiện tại, Colab | 0,742001 / 0,576807 |
| Công bố 09/12, CICIDS-2017 | 0,7468 / 0,6398 |
| Công bố 09/12, NSL-KDD | 0,7416 / 0,5278 |

Dữ liệu đã tiền xử lý giống nhau (cùng hash; với CICIDS chỉ `meta.json` khác). Mã ngày 09/12 chạy trong môi trường hiện tại cho đúng số hiện tại, nên ở lượt kiểm này mã không phải nguyên nhân. Image local đang dùng được tạo ngày 13/12, sau lượt 09/12, và lượt đó không ghi phiên bản thư viện. Vì vậy nhiều khả năng môi trường đã đổi. Đây là suy luận bằng loại trừ: không quan sát được môi trường cũ và không chỉ ra được thành phần nào.

Số mới còn trùng với các lượt khác, chạy độc lập với lượt này:

- Cột macro-F1 end-to-end trong [E5 NSL-KDD](../e5-nsl-full-multiseed.md) và [E5 CICIDS-2017](../e5-cicids-full-multiseed.md), đề ngày 14/12, trùng đến 4 chữ số với hai tầng TabNet của E3 mới ở cả 10 lượt.
- Lượt tuning 21/12 (TabNet một tầng không được tuning) trùng số đếm cổng và macro-F1 test ở cả 10 lượt.
- Replay Colab 20/12 đã cho đúng 40/40 macro-F1 test của E2 mới. Lệch so với bảng công bố đã có từ lúc đó, nhưng [receipt 20/12](colab-full-replay-20261220.md) không ghi.

Từ đó, bảng E2, E3, E4 lấy số của lượt 22/12, áp dụng cho **toàn bộ** ô chứ không chọn từng ô cao hơn: [E2](e2-matched-20261222/e2-matched-runs.csv), [E3](e3-matched-20261222/metrics.csv), [E4](e4-review-20261222/review-flag.csv), xuất bằng `scripts/export_matched_results.py`. Số 09/12 giữ nguyên ở `e2-matched/`, `e3-matched/`, `e4-review/`; việc xác minh bundle cũ vẫn dùng các file đó.

Kết luận của RQ1 và RQ2 không đổi. LightGBM một tầng vẫn cao hơn hai tầng dùng TabNet, và k-Means SMOTE không cao hơn không resample.

## Giới hạn

- Phép kiểm mã ngày 09/12 mới làm cho một lượt (CICIDS-2017, không resample, seed 42).
- Lượt này dùng lại cùng split; CICIDS-2017 và SIMARGL chia theo dòng hoặc theo vector, không phải holdout theo capture.
- Model, checkpoint và file giải thích từng cảnh báo chỉ lưu local, không đưa lên git.
- Đây là tái lập nghiên cứu offline, không phải nghiệm thu vận hành.
