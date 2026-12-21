# E8: UNSW-NB15 10 lớp với LightGBM (P7, tùy chọn)

Written for: người tiếp quản repo và người hướng dẫn đọc kết quả E8.

**Trạng thái:** đã chạy 5 seed (42–46). **Nguồn dữ liệu chưa xác minh được là bản gốc.** Đọc phần "Nguồn dữ liệu" trước khi trích số liệu.

## Nguồn dữ liệu

- Dữ liệu: Hugging Face mirror `wwydmanski/UNSW-NB15`, một bản dẫn xuất từ upload Kaggle `dhoogla/unswnb15`. Trang mirror nói thay đổi so với bộ train/test chính thức là tối thiểu, nhằm giảm dung lượng.
- Trang chính thức research.unsw.edu.au trả 503 (Retry-After 24 giờ) khi kiểm tra ngày 21/12/2026. Không lấy được checksum chính thức để so sánh, nên **không xác minh được mirror có đúng với bản gốc**.
- Tên file trong mirror bị đảo so với bộ chính thức. `train.parquet` có 82.332 dòng, `test.parquet` có 175.341 dòng. Kích thước chính thức là training-set 175.341 và testing-set 82.332. E8 dùng kích thước chính thức: `test.parquet` làm tập train, `train.parquet` làm tập test.
- Hash của file gốc tải về (tính ngày 21/12/2026):
  - `train.parquet`: `a0270aeb2219aaa686551cdf6d4f94c4478b69f819225176149606cd1492d5e1`
  - `test.parquet`: `f6989e65032e75770f37a5fa64d1d556effd6ac6240c99b0ab4df73b490c1918`
- Chuyển đổi một lần từ parquet sang CSV (chạy trong container có mạng, vì runner repo chạy không có mạng):
  ```bash
  docker run --rm -v "$PWD/.local/data/unsw-nb15-wwydmanski:/d" xai-ids:core sh -c \
    "pip install -q pyarrow==17.0.0 && python -c \"import pandas as pd; \
    pd.read_parquet('/d/test.parquet').to_csv('/d/train_official_175341.csv', index=False); \
    pd.read_parquet('/d/train.parquet').to_csv('/d/test_official_82332.csv', index=False)\""
  ```

## Giao thức (khóa trước khi chạy)

- Nhãn: `attack_cat`, 10 lớp. `Normal` là lớp bình thường.
- Đặc trưng: 34 cột không phải nhãn. `proto`, `service`, `state` được one-hot, fit trên train. Các cột số được MaxAbs scale, fit trên train. Sau mã hóa có 184 đặc trưng.
- Train: 175.341 dòng. Validation: 10% của train, phân tầng, theo seed. Test: 82.332 dòng, chấm đúng một lần cho mỗi seed.
- Không loại trùng lặp, không oversampling. Khác với E7: E7 loại trùng lặp, E8 thì không, vì UNSW có nhiều dòng trùng hợp lệ.
- Mô hình: LightGBM đa lớp, cấu hình giống E7 và baseline E1/P0 (`class_weight=balanced`, `n_estimators=1000`, early stopping trên validation multi_logloss, patience 50).
- Mã: [Framework/e8_unsw_nb15.py](../Framework/e8_unsw_nb15.py).

Số dòng theo lớp, train: Normal 56.000, Generic 40.000, Exploits 33.393, Fuzzers 18.184, DoS 12.264, Reconnaissance 10.491, Analysis 2.000, Backdoor 1.746, Shellcode 1.133, Worms 130.

Số dòng theo lớp, test: Normal 37.000, Generic 18.871, Exploits 11.132, Fuzzers 6.062, DoS 4.089, Reconnaissance 3.496, Analysis 677, Backdoor 583, Shellcode 378, Worms 44.

## Kết quả (test, trung bình ± SD qua 5 seed)

Macro-F1 = **0,5014 ± 0,0031**. Chi tiết theo seed: 0,5018 / 0,4982 / 0,5051 / 0,5034 / 0,4984.

Trong bảng, FNR là 1 − recall của lớp đó. Với lớp Normal, con số này là tỷ lệ Normal bị báo thành tấn công, tức báo động giả. Không phải tỷ lệ bỏ sót.

| Lớp | Support test | FNR | F1 |
|---|---|---|---|
| Normal | 37.000 | 0,3534 ± 0,0044 | 0,7781 ± 0,0031 |
| Generic | 18.871 | 0,0301 ± 0,0008 | 0,9837 ± 0,0005 |
| Reconnaissance | 3.496 | 0,1658 ± 0,0024 | 0,8570 ± 0,0012 |
| Fuzzers | 6.062 | 0,2895 ± 0,0034 | 0,3989 ± 0,0019 |
| Exploits | 11.132 | 0,3977 ± 0,0042 | 0,6873 ± 0,0012 |
| Backdoor | 583 | 0,3952 ± 0,0251 | 0,1031 ± 0,0042 |
| Shellcode | 378 | 0,1656 ± 0,0110 | 0,3935 ± 0,0192 |
| Worms | 44 | 0,4818 ± 0,0566 | 0,5256 ± 0,0386 |
| DoS | 4.089 | 0,8117 ± 0,0067 | 0,2397 ± 0,0084 |
| Analysis | 677 | 0,8928 ± 0,0255 | 0,0470 ± 0,0091 |

Receipt: [docs/results/e8-unsw-nb15-20261221.json](results/e8-unsw-nb15-20261221.json) và [docs/results/e8-unsw-nb15-per-class-20261221.csv](results/e8-unsw-nb15-per-class-20261221.csv).

## Đọc kết quả

- DoS và Analysis có FNR trên 80%. Tức là phần lớn hai lớp này bị lẫn sang lớp khác, không chỉ là ít mẫu.
- Generic có F1 cao nhất vì có nhiều mẫu nhất. Các lớp ít mẫu (Worms 44, Shellcode 378, Backdoor 583) dao động lớn theo seed.
- Không so với bài [B] theo từng lớp vì tài liệu tóm tắt trong repo chỉ có số nhị phân cho UNSW (LightGBM FNR 0,019, FPR 0,002). Không có số đa lớp để đối chiếu.

## Giới hạn

- Nguồn chưa xác minh. Nếu mirror khác bản gốc về dòng hoặc nhãn, mọi số liệu ở trên không đại diện cho UNSW-NB15 gốc. Cần chạy lại khi có bản chính thức và checksum.
- Chia theo bộ train/test chính thức, không theo capture hay phiên. Không có holdout độc lập.
- Không phải bằng chứng cho RQ1–RQ5 và không thay đổi kết luận đã ghi trong sổ đóng.
