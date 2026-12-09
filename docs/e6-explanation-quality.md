# E6: kiểm định chất lượng giải thích, pilot NSL-KDD

Giữ gate và trọng số seed 42. Trên KDDTest+ lấy có seed 101 bốn dòng đã
qua gate ở mỗi nhóm nhãn thật (Normal, DoS, Probe, R2L, U2R), tổng
**20 alert**, gồm 4 báo giả. Đây là mẫu phân tầng cố ý, không đại diện
tần suất lớp; chưa phải đánh giá E6 trên các bộ hoặc model seed khác.

Thiết lập: top 5 nhóm, 8 donor train thật cho mỗi alert, background 512
dòng train không resample; LIME 500 perturbations, seeds 42/43/44. Dùng
cùng donor và số nhóm để so nhóm xếp cao với nhóm chọn ngẫu nhiên. Thay
trọn nhóm one-hot protocol/service/flag giữ tính loại trừ của nhóm, **không
đảm bảo mọi ràng buộc giữa các trường flow**. Đo thay đổi tuyệt đối trên
điểm Attack ở Stage 1 và điểm lớp dự đoán cố định ở Stage 2; không so trực
tiếp bằng nhau giữa hai tầng.

| Phương pháp | Đổi top nhóm: mean Δ điểm tuyệt đối | Đổi nhóm ngẫu nhiên | Chênh lệch ghép cặp | p50 / p95 giải thích, ms |
|---|---:|---:|---:|---:|
| TreeSHAP Stage 1 | 0,422 | 0,091 | +0,331 | 2,4 / 2,9 |
| TabNet masks Stage 2 | 0,353 | 0,133 | +0,220 | 2,9 / 3,6 |
| LIME thường Stage 2 | 0,475 | 0,133 | +0,342 | 459 / 507 |
| LIME gộp one-hot Stage 2 | 0,415 | 0,145 | +0,269 | 159 / 181 |

TreeSHAP raw margin được tái dựng với sai số lớn nhất **3,47 × 10⁻¹⁴**.
Kiểm tra donor có ích nhưng không chứng minh quan hệ nhân quả. Mask vô
hướng, nên có thể làm điểm tăng hoặc giảm. Bảng JSON cũng lưu chênh lệch
có hướng. Latency một dòng CPU 2 thread, sau warm-up, không gồm load, I/O
hay vòng kiểm định donor; 20 lần cho TreeSHAP/masks, 60 cho mỗi LIME.

| LIME Stage 2 | R² surrogate median | Jaccard top-k giữa seed (mean) | Jaccard với masks, cùng alert (mean) |
|---|---:|---:|---:|
| Thường | 0,243 | 0,662 | 0,286 |
| Gộp one-hot | 0,126 | 0,390 | 0,197 |

R² là fit cục bộ **trên các lân cận do mỗi LIME tự lấy**, nên không phải
phép đối chiếu chung một tập perturbation. Phiên bản gộp giữ được schema
one-hot và nhanh hơn trong pilot nhưng chưa ổn định, không thể mặc định
là tốt hơn chỉ vì hợp lệ hơn. Agreement thấp không tự chứng minh phương
pháp nào sai, vì masks và LIME trả lời khác nhau. Chỉ dùng LIME như gợi ý
để kiểm tra; không trình bày như bằng chứng nguyên nhân.

[Số liệu tổng hợp, kích thước mẫu và fingerprint](results/e6-nsl-pilot.json).
Không đăng ID alert, dữ liệu gốc hay model. 82 tests tự động đạt.

```sh
python Framework/e6_explanation_audit.py --prepared-dir PREPARED_NSL \
  --stage1-dir NSL_STAGE1_SEED42 --e2-root E2_RUNS --out e6-nsl-pilot.json
```
