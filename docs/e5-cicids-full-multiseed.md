# E5 full census CICIDS-2017: năm seed

**Hoàn tất 5/5 seed, 14/12/2026.** Mỗi seed chấm toàn bộ 277.776 dòng test của cùng split theo dòng CICIDS-2017, rồi giải thích mọi dòng qua gate. Bộ kiểm tra đối chiếu E1 receipt, Core bundle/evaluation, threshold, nguồn, hash mã, summary và 136 shard cho từng seed. Chi tiết và ma trận nhầm lẫn theo seed nằm trong [JSON có thể tái sinh/kiểm tra](results/e5-cicids-full-multiseed.json); shard và bundle ở `.local/runs/`.

Đây là năm lần huấn luyện trên cùng holdout, không phải năm capture hoặc test độc lập. Dữ liệu đã chuẩn hóa/khử dòng trùng theo pipeline CICIDS hiện tại; 1.990 dòng mang vector đặc trưng trùng nhưng nhãn khác được xử lý theo quy tắc curation ghi ở [nguồn và holdout](data-provenance-and-holdout.md). Không suy rộng các chỉ số thành hiệu năng ngoài split.

## Cấu hình và coverage

- Threshold Stage 1 chọn từ validation với mục tiêu FPR tối đa 1%; không tuning trên test. Mỗi seed có threshold riêng và khớp E1/Core.
- LightGBM Stage 1 dùng TreeSHAP path-dependent raw margin; TabNet Stage 2 dùng masks và LIME cho lớp tấn công được dự đoán. Background TreeSHAP gồm 512 dòng train thật; LIME dùng 500 perturbations/alert, top 8, seed cố định theo model seed và shard. Không giải thích dòng bị gate bỏ sót. Stage 1 LIME `P(Attack)` chạy bổ sung trên cùng split, có kết quả và receipt riêng trong [census Stage 1 LIME ba nguồn](e5-stage1-lime-full-census.md); E6 Stage 1 trước đó chỉ chấm mẫu anchor.
- Mỗi seed có 136 shard liên tục (2.048 dòng, shard cuối ngắn hơn), 2 CPU thread; tất cả **129.023/129.023** lượt alert được giải thích, không thiếu LIME R². Tổng là **1.388.880 dòng-seed** trên cùng test split. Sai số additivity TreeSHAP lớn nhất là `9,06×10⁻¹⁴`.

## Kết quả theo seed

| Seed | Gate alert / giải thích | Stage 1 FPR / FNR test | End-to-end macro-F1 | LIME R² mean; p50 / p95 | LIME p50 / p95 ms |
|---:|---:|---:|---:|---:|---:|
| 42 | 25.827 / 25.827 | 1,0370% / 0,0086% | 0,5517 | 0,1439; 0,1425 / 0,2054 | 17,1 / 34,0 |
| 43 | 25.881 / 25.881 | 1,0578% / 0,0043% | 0,5692 | 0,2036; 0,2118 / 0,2714 | 16,5 / 21,0 |
| 44 | 25.768 / 25.768 | 1,0138% / 0,0086% | 0,4862 | 0,2231; 0,2374 / 0,3017 | 18,5 / 33,4 |
| 45 | 25.766 / 25.766 | 1,0134% / 0,0129% | 0,5711 | 0,2540; 0,2558 / 0,3523 | 20,9 / 32,2 |
| 46 | 25.781 / 25.781 | 1,0185% / 0,0043% | 0,5251 | 0,1798; 0,1825 / 0,2334 | 24,2 / 35,9 |

Trên 5 seed, Stage 1 test FPR trung bình **1,0281% ± 0,0192 điểm phần trăm** (SD mẫu); FNR **0,00776% ± 0,00361 điểm phần trăm**. End-to-end macro-F1 trung bình **0,5406 ± 0,0356 SD** (min–max 0,4862–0,5711). Chỉ số này gồm quyết định của gate và Stage 2 trên toàn bộ test; các dòng bị gate chặn được tính về BENIGN. LIME R² trung bình của từng seed là **0,2009 ± 0,0419 SD**; trung bình các p50 là **0,2060 ± 0,0450 SD** (min–max 0,1425–0,2558). Fidelity surrogate còn thấp và thay đổi theo seed; coverage không chứng minh lời giải thích trung thành.

Latency p50/p95 trung bình giữa seed là **19,4 / 31,3 ms**, riêng thời gian lời gọi LIME trên Docker CPU 2 thread. Không gồm verify/load bundle, routing, process startup hoặc I/O; đây không phải SLA.

## Kết quả end-to-end theo lớp

Các chỉ số dưới đây tính trên mọi dòng test: mẫu không qua gate trở thành BENIGN; do đó các số là end-to-end, không phải oracle Stage 2. Precision/recall/F1 hiển thị mean ± SD mẫu qua 5 seed; support là số nhãn thật cố định. Missed-at-gate là mean số attack mỗi seed.

| Nhãn thật | Support | Precision | Recall | F1 | Bỏ sót tại gate / seed |
|---|---:|---:|---:|---:|---:|
| BENIGN | 254.587 | 1,0000 ± 0,0000 | 0,9897 ± 0,0002 | 0,9948 ± 0,0001 | — |
| DoS/DDoS | 22.019 | 0,9958 ± 0,0014 | 0,9875 ± 0,0063 | 0,9916 ± 0,0031 | 0,6 |
| PortScan | 671 | 0,5198 ± 0,1778 | 0,8265 ± 0,1575 | 0,6048 ± 0,0520 | 0 |
| Brute Force | 212 | 0,4533 ± 0,2326 | 0,9896 ± 0,0062 | 0,5913 ± 0,2369 | 0 |
| Web Attack | 41 | 0,0727 ± 0,0703 | 0,8976 ± 0,1745 | 0,1227 ± 0,0985 | 1,2 |
| Bot | 235 | 0,2906 ± 0,0223 | 0,8400 ± 0,1525 | 0,4290 ± 0,0302 | 0 |
| Infiltration | 11 | 0,0260 ± 0,0161 | 1,0000 ± 0,0000 | 0,0503 ± 0,0302 | 0 |

Web Attack và Infiltration có precision/F1 rất thấp, với support test chỉ 41 và 11; PortScan, Brute Force và Bot cũng có precision thấp hoặc biến động lớn. Không nên rút ra kết luận chắc chắn về các lớp support nhỏ từ split này. Gate bỏ sót tổng cộng 1,2 Web Attack và 0,6 DoS/DDoS mỗi seed trung bình; các lớp khác không có mẫu bị gate bỏ sót trong năm lần này.

## Chạy lại và phạm vi

Tạo bundle từng seed bằng `Framework/cic_core.py train`, rồi census bằng `Framework/e5_full_cic.py`. Để tái kiểm/chạy lại báo cáo đa seed:

```sh
scripts/local.sh run python Framework/e5_cic_multiseed_report.py \
  --run-root /work --e1-root /work/e1-xai-stage1-cicids \
  --out /work/e5-cicids-full-multiseed.json
```

Đây là receipt E5 full census cho Stage 1 TreeSHAP và Stage 2 masks/LIME trên NSL/CICIDS, đủ năm seed. Stage 1 LIME `P(Attack)` có census riêng đủ năm seed trên cả ba nguồn, được ghi trong [báo cáo và receipt Stage 1 LIME](e5-stage1-lime-full-census.md); các receipt ở trang này không lưu bundle kết hợp cả hai tầng cho từng alert. Vẫn là cùng benchmark/test split đã dùng trong E1, không có capture CICIDS độc lập mới. E5 SIMARGL dùng SIMARGL2021 public v1 `LABEL`, không phải sensor `ALERT` của SIMARGL2022. E6 chưa đủ coverage phương pháp/tầng/dataset; E6 Stage 1 LIME cho thấy fidelity trái chiều theo dataset và kém baseline trên CICIDS/SIMARGL. Không diễn giải attribution là nguyên nhân.
