# Giao thức tuning TabNet Stage 2 (khóa trước khi chạy, 21/12/2026)

## Mục tiêu

Yêu cầu gốc (DOCX mục 4.1, E2) là tinh chỉnh siêu tham số TabNet trên validation. Trước đây TabNet dùng tham số cố định, nên E2 chỉ so các phương pháp resampling với một cấu hình duy nhất. Tài liệu này khóa cách tuning, để kết quả không phụ thuộc vào việc chọn sau khi đã xem test.

## Phạm vi

- Dữ liệu: NSL-KDD và CICIDS-2017, seed 42 (bộ prepared hiện có).
- Stage 2, chỉ tấn công (attack-only), giống `Framework/stage2.py`.
- Không resampling (`resample=none`). k-Means SMOTE được tuning ở đợt riêng, ghi ở cuối tài liệu.
- Tuning chỉ trên seed 42. Cấu hình chọn được sẽ dùng để chạy lại E2 trên 5 seed ở bước sau, không thay bảng E2 cũ.

## Lưới tìm kiếm (24 cấu hình, cố định)

| Tham số | Giá trị |
|---|---|
| `n_d` = `n_a` | 8, 16, 32 |
| `n_steps` | 3, 5 |
| `lambda_sparse` | 1e-3, 1e-4 |
| `learning_rate` | 2e-2, 1e-2 |

Giữ nguyên mặc định: `gamma=1.3`, `batch_size=1024`, `virtual_batch_size=128`, `max_epochs=100`, `patience=10`.

## Quy tắc chọn

- Mỗi cấu hình train trên train, early stop theo validation log-loss (như `TabNetModel`), rồi chấm macro-F1 trên validation.
- Chọn cấu hình có validation macro-F1 cao nhất. Nếu hai cấu hình bằng nhau, chọn cấu hình có `n_d` nhỏ hơn.
- Tập test không được đọc. Script `Framework/tabnet_tuning.py` chỉ mở `X_train`, `Y_train`, `X_val`, `Y_val`.

## Đầu ra

- `trials.json`: toàn bộ 24 cấu hình, macro-F1 validation, best epoch, thời gian.
- `best.json`: cấu hình được chọn, ghi "selected_on: validation macro-F1".

## Môi trường

- NSL-KDD: chạy trong Docker `xai-ids:core` (CPU).
- CICIDS-2017: chạy trên Colab T4 (`pytorch-tabnet==4.1.0`, các gói khác theo image Colab). Ghi lại phiên bản trong receipt.

## Giới hạn đã biết

- Chỉ một seed để tuning. Cấu hình chọn được có thể không tối ưu cho seed khác.
- Lưới nhỏ (24 cấu hình). Không phải tối ưu toàn cục.
- Môi trường khác nhau giữa CPU và GPU có thể cho kết quả khác đôi chút, nên mỗi receipt ghi rõ môi trường.

## Kết quả tuning (21/12/2026)

| Dataset | Cấu hình được chọn (validation macro-F1) | Số cấu hình | Môi trường |
|---|---|---|---|
| NSL-KDD, seed 42 | n_d=n_a=16, n_steps=3, lambda=1e-4, lr=2e-2 — 0,9997 | 24 | Docker CPU |
| CICIDS-2017, seed 42 | n_d=n_a=32, n_steps=5, lambda=1e-4, lr=2e-2 — 0,9354 | 24 | Colab T4 |

Receipt: `docs/results/tabnet-tuning-*-20261221.json` (trials và best).

Ghi chú vận hành:
- CICIDS trên Colab bị ngắt kết nối giữa chừng (lần đầu sau 16 cấu hình, lần hai sau 18). Phần còn lại được chạy tiếp bằng `--resume`, không chạy lại cấu hình đã có. Các cấu hình đã ghi không đổi.
- Validation NSL rất sát 1 (0,9997 cho cấu hình tốt nhất, và nhiều cấu hình khác trên 0,95). Điều này khớp với ghi chú đã có trong sổ: validation NSL tách quá dễ.
- Tuning chỉ trên seed 42. E2/E3 đã chạy lại với cấu hình mới trên 5 seed: [kết quả](e2-e3-tuned-tabnet.md).

## Tuning k-Means SMOTE (21/12/2026, seed 42)

Giao thức: cố định TabNet theo cấu hình đã chọn ở trên (`best.json` của từng bộ), chỉ đổi bộ lấy mẫu.
Lưới 6 cấu hình: `kmeans_clusters` ∈ {50, 100, 200} × `k_neighbors` ∈ {2, 5}. Chỉ resample tập train.
Chọn theo validation macro-F1; hòa thì ít cụm hơn, rồi k nhỏ hơn. Script: `Framework/kmeans_smote_tuning.py`.

| Dataset | Cấu hình được chọn | Val macro-F1 (được chọn) | Các cấu hình khác (val macro-F1) | Môi trường |
|---|---|---|---|---|
| NSL-KDD, seed 42 | clusters=200, k=2 | 0,9984 | 50/2 0,9730; 50/5 0,9350; 100/2 0,9673; 100/5 0,9955; 200/5 0,9726 | Docker CPU |
| CICIDS-2017, seed 42 | clusters=200, k=2 | 0,7875 | 50/2 0,7842; 50/5 0,7413; 100/2 0,7660; 100/5 0,7735; 200/5 0,7784 | Colab T4 |

Receipt: `docs/results/kmeans-smote-tuning-{nsl,cic}-seed42-{trials,best}-20261221.json`.

Ghi chú:
- Mặc định cũ (100 cụm, k=2) không được chọn ở cả hai bộ. Trên NSL nó đạt 0,9673, thấp hơn lựa chọn.
- Ở NSL, cấu hình 50 cụm gặp lỗi của k-Means SMOTE với lớp 3 của Stage 2 (U2R): không đủ mẫu trong cụm, nên dùng SMOTE dự phòng. Nhật ký lưu trong `fallback_reasons`.
- Ở CIC, cả 6 cấu hình đều có dự phòng SMOTE cho 2–3 lớp. Khoảng macro-F1 giữa các cấu hình là 0,74–0,79 (NSL: 0,94–1,00) và ba cấu hình đầu chỉ cách nhau 0,009, nên không nên diễn giải lựa chọn 200/2 là tối ưu ổn định; chỉ có một seed.
- TabNet được cố định theo cấu hình tuning với `resample=none`, không tuning lại cùng lúc với bộ lấy mẫu. Đây là hạn chế của giao thức này.
- Validation NSL tiếp tục rất sát 1.
- E2/E3 đã chạy lại với bộ lấy mẫu và cấu hình TabNet này: [kết quả](e2-e3-tuned-tabnet.md).

## Chạy lại có gắn định danh (22/12/2026)

Receipt ngày 21/12 không ghi hash dữ liệu, hash code và phiên bản gói, dù giao thức ở trên đã hứa ghi phiên bản môi trường. Script tuning nay ghi các thông tin đó vào `trials.json` và `best.json` (khóa `identity`), và từ chối `--resume` khi chúng khác đi.

Cả 60 lượt được chạy lại từ đầu với code này: NSL-KDD trong Docker `xai-ids:core` trên CPU, CICIDS-2017 trên Colab T4. Macro-F1 validation của từng cấu hình trùng với receipt ngày 21/12 (chênh lệch lớn nhất 0,0000 khi làm tròn bốn chữ số), và cấu hình được chọn không đổi ở cả bốn lượt tìm kiếm. Vì vậy các lượt E2/E3 đã chạy với cấu hình đã chọn vẫn dùng được.

Receipt mới: `docs/results/*-bound-20261222.json`. Định danh chỉ chứng minh lượt chạy lại; receipt ngày 21/12 vẫn được giữ và không được bổ sung hash sau.

Giới hạn không đổi: một seed; TabNet được chọn trước rồi mới chọn bộ lấy mẫu; `gamma`, `batch_size` và `virtual_batch_size` không được tìm kiếm.
