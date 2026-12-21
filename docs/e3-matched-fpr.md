# E3: đối chứng end-to-end tại cùng ngân sách FPR validation

Dùng toàn bộ split đã tiền xử lý NSL-KDD và CICIDS-2017, seed 42–46.
NSL giữ KDDTest+ chuẩn; CICIDS là split theo dòng, không phải giữ riêng ngày.
Không lấy mẫu bớt dòng. Cấu hình Stage 2 theo thiết kế bàn giao được giữ
trong bảng, kể cả khi E2 chọn một đối chứng khác theo validation.

- Hai tầng theo thiết kế: Stage 1 LightGBM, Stage 2 TabNet k-Means SMOTE.
- Hai tầng đối chứng: cùng Stage 1, Stage 2 LightGBM multiclass attack-only.
- Một tầng LightGBM và TabNet multiclass, không resample. Đây là đối chứng
  full-data không resample; TabNet có cân bằng một tầng là đối chứng phụ
  có thể chạy riêng, không đồng nhất với cấu hình này.
- Tái sử dụng trọng số từ E2 chỉ khi fingerprint split khớp; so cùng seed.
  TabNet một tầng tối đa 13 epoch NSL và 3 epoch CICIDS (xấp xỉ ngân sách
  số lần cập nhật của E2, không khẳng định ngang nhau về thời gian hoặc
  số mẫu thấy). LightGBM dùng early stopping mặc định.
- Chọn ngưỡng từng hệ trên validation hướng tới FPR 1%. Một tầng dùng
  `1 - P(Normal)` để quyết định, rồi chọn lớp tấn công có điểm cao nhất.
  Hai tầng không thực thi Stage 2 trên dòng không qua ngưỡng.
  Bảng test giữ ngưỡng cố định; hai FPR test thực tế có thể khác nhau.
- Báo FNR/FPR nhị phân, macro-F1 đa lớp, MCC, hỗ trợ từng lớp và số
  cảnh báo được phát hiện nhưng phân loại sai. Không công bố multiclass
  AUC từ điểm Stage 2 trên những dòng đã bị gate loại.

```sh
python Framework/e3_prepare.py --nsl-kdd DATA_NSL --cicids-2017 DATA_CIC   --e2-root E2_RUNS --out E3_RUNS
python Framework/e3_matched_fpr.py --data-dir DATA_NSL --e2-root E2_RUNS   --run-root E3_RUNS --dataset nsl-kdd --kind two-tabnet --seed 42 --out audit.json
```

Runner `e3_prepare.py` phiên bản manifest schema 2 ràng buộc split/dataset,
recipe, nguồn mã (gồm chính wrapper), số luồng và policy checkpoint. Mỗi
`done.json` được kiểm lại cả inventory lẫn SHA-256 của từng artifact trước khi
reuse; marker còn tồn tại nhưng artifact bị đổi sẽ dừng và giữ nguyên output.
TabNet dùng checkpoint epoch có identity validation của `tabnet_model.py`.
Khi job bị gián đoạn, log/artifact dở được chuyển vào `.incomplete/`, còn
checkpoint giữ tại chỗ để tiếp tục đúng seed; Stage 1 và LightGBM chưa có
checkpoint nên chạy lại từ đầu sau khi phần dở được lưu. Mặc định runner dùng
một subprocess với hai luồng, phù hợp profile Docker local 2 CPU; có thể chỉ
định `--workers` và `--threads-per-worker`. Manifest v1 cũ không tự đổi sang
schema mới: dùng output root mới khi chạy lại recipe này. Artifact E3 lịch sử
vẫn được downstream validator đọc theo manifest/receipt gốc.

Lặp với `two-lgbm` và `single`, cả 5 seed hai bộ. Chỉ dùng dữ liệu và
checkpoint đáng tin cậy do pipeline tạo. Không đăng trọng số, dòng dữ liệu
hay log có thông tin riêng. [Trạng thái dự án](project-status.md).

[Kết quả đủ 40 đánh giá](e3-matched-results.md).
