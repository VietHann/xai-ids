# E5 · TreeSHAP Stage 1 trên toàn bộ alert, 5 seed

**Bổ sung ngày 14/12/2026:** census TreeSHAP đã chạy đủ test split NSL-KDD và CICIDS-2017 trên LightGBM seed 42–46. Mỗi seed được train lại từ prepared artifact E1, threshold được chọn trên validation, và cả threshold, metric validation/test, metric theo lớp cùng hash input đều phải trùng receipt E1 trước khi giải thích. Đây là cùng các split E1 đã công bố, không phải kiểm định độc lập mới.

## Kết quả phát hiện và coverage giải thích

| Bộ dữ liệu | Test mỗi seed | Alert qua gate, mean/seed | FPR test | FNR test | F1 | ROC-AUC | AP | TreeSHAP ms/alert | Max additivity error |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NSL-KDD | 22.544 | 11.392,0 | 8,4440% ± 0,0000 điểm % | 17,6186% ± 0,0000 điểm % | 0,87282 ± 0,00000 | 0,960863 ± 0,000000 | 0,965992 ± 0,000000 | 0,640 ± 0,013 | 4,17e-14 |
| CICIDS-2017 | 277.776 | 25.804,6 | 1,0281% ± 0,0192 điểm % | 0,00776% ± 0,00361 điểm % | 0,94654 ± 0,00093 | 0,999983 ± 0,000001 | 0,999821 ± 0,000005 | 0,642 ± 0,043 | 9,06e-14 |

Mỗi model seed đã có giải thích cho **100% alert mà gate đưa vào Attack**, không phải 100% test rows. NSL giữ nguyên support test theo nhãn thật: Normal 9.711, DoS 7.460, Probe 2.421, R2L 2.885, U2R 67. Mean alert counts lần lượt 820, 7.008, 2.396, 1.120 và 48. Trên CICIDS, support là BENIGN 254.587, DoS/DDoS 22.019, PortScan 671, Brute Force 212, Web Attack 41, Bot 235, Infiltration 11; mean routed counts là 2.617,4; 22.018,4; 671; 212; 39,8; 235; và 11. Các lớp ít mẫu cần đọc cùng support, không suy từ ranking như độ chắc chắn thống kê.

NSL có SD bằng 0 trên các metric hiển thị vì năm lần LightGBM fit tái tạo cùng dự đoán/threshold trong cấu hình này; không diễn giải đây là độ bất định nhỏ giữa các mô hình độc lập. CICIDS có biến thiên theo seed như trong bảng.

TreeSHAP dùng path-dependent tree cover đã học trên train và giải thích **raw margin nhị phân Attack**. Additivity được kiểm cho từng alert. Thời gian là phần gọi TreeSHAP theo batch trong tiến trình, không gồm train, threshold, load, I/O hay phục vụ đồng thời; không phải SLA. Ngưỡng chọn validation; FPR test NSL vẫn 8,44%, CICIDS khoảng 1,03%, nên census XAI không làm chất lượng gate tốt hơn.

## Tổng hợp feature attribution

Global mean absolute SHAP được tính trong nhóm alert qua gate theo lớp thật, trước hết riêng từng seed rồi mới tổng hợp. Ở NSL, `src_bytes`, `service_private`, `dst_host_srv_count` đứng trong các vị trí cao nhất trên nhiều lớp. Ở CICIDS, `Destination Port`, `Init_Win_bytes_forward`, `Init_Win_bytes_backward` và các độ dài/độ lệch gói thường nằm đầu bảng, tùy lớp. Báo cáo JSON có mean/SD signed và absolute SHAP đầy đủ cho mọi feature/lớp. Đây là hành vi của model trên split này, không phải quan hệ nhân quả.

| Artifact | Nội dung |
|---|---|
| [NSL-KDD aggregate JSON](results/e5-stage1-multiseed-nsl.json) | 5 seed, support/coverage, metric mean/SD, attribution toàn bộ feature theo lớp, hash manifest |
| [CICIDS-2017 aggregate JSON](results/e5-stage1-multiseed-cicids.json) | 5 seed, support/coverage, metric mean/SD, attribution toàn bộ feature theo lớp, hash manifest |
| [Runner](../Framework/e5_stage1_multiseed.py) | E1 parity, TreeSHAP + Stage 1 LIME, JSONL gzip/HTML; có thể chạy từng seed trong cùng manifest và resume seed đã hoàn tất |

Mỗi alert có JSONL gzip và HTML ví dụ chỉ trong `.local/runs/e5-nsl-stage1-multiseed` và `.local/runs/e5-cicids-stage1-multiseed`; không đưa dữ liệu theo dòng lên Git. E1 seed receipts tái lập đã lưu ở `.local/runs/e1-xai-stage1-nsl` và `.local/runs/e1-xai-stage1-cicids`. Runner xác minh receipt, SHA từng prepared file, coverage toàn test và TreeSHAP additivity trước khi viết summary.

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python Framework/e1_matrix.py \
  --nsl-kdd /work/nsl-seed42/prepared --out /work/e1-xai-stage1-nsl \
  --models lgbm --seeds 42 43 44 45 46 --max-fpr .01 --max-epochs 30 --patience 5
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python Framework/e5_stage1_multiseed.py \
  --dataset nsl-kdd --data-dir /work/nsl-seed42/prepared \
  --e1-results /work/e1-xai-stage1-nsl --out /work/e5-nsl-stage1-multiseed \
  --seeds 42 43 44 45 46 --max-fpr .01 --max-epochs 30 --patience 5
```

Thay `--nsl-kdd` bằng `--cicids-2017`, `nsl-kdd` bằng `cicids-2017`, và thư mục output tương ứng để chạy CICIDS. Dùng lại đúng output khi resume; manifest từ chối tiếp tục nếu khác input, mã, E1 receipt hoặc cấu hình.

## Phạm vi chưa khép

Các JSON và số liệu ở trên là E5 Stage 1 **TreeSHAP census** đã chạy. Runner hiện đã được mở rộng để sinh thêm Stage 1 LIME từ nền train thật, nhưng bản sửa này mới qua kiểm thử phần mềm và smoke test vài alert SIMARGL; **chưa sinh receipt full-alert LIME nào**. E5 full NSL và CICIDS có Stage 1 TreeSHAP cùng Stage 2 masks/LIME đủ 5 seed ([NSL](e5-nsl-full-multiseed.md), [CICIDS](e5-cicids-full-multiseed.md)); Stage 1 LIME full-alert chưa có trong các receipt đó. Artifact SIMARGL hiện tại cũng chỉ là TreeSHAP Stage 1; E6 Stage 1 LIME trên SIMARGL là 90 anchor, không phải E5 census. Các split vẫn là split E1 đã dùng, không phải capture độc lập mới. XAI toàn dự án chưa hoàn tất E5/E6. [E5 SIMARGL public-LABEL](e5-simargl-public.md) dùng curation nhãn toàn archive trước split; strict holdout trước đó không có DoS ở validation/test. Không gộp các nguồn/split này thành kiểm định capture độc lập.
