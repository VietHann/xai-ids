# CICIDS-2017: demo E5 và pilot E6, một seed

Giữ LightGBM, TabNet k-Means SMOTE và ngưỡng đã chọn của E2/E3 seed 42.
Dùng **CICIDS chia theo dòng**, dữ liệu đầu vào đã qua biến đổi; không
phải [CICIDS tách ngày](cicids-day-baselines.md) hay bằng chứng triển khai.
Split và checkpoint phải khớp manifest; E6 tính lại điểm Stage 1 trên
dòng được chọn và đối chiếu với điểm test đã lưu.

## E5: chạy demo qua cả hai nhánh

Kết quả khi lấy 8 dòng holdout có chủ đích: 4 qua gate, 4 không qua.
Cả 4 cảnh báo có TreeSHAP, TabNet Masks và LIME cho đúng lớp Stage 2 dự
đoán, kiểm trong JSON và HTML. Sai số TreeSHAP raw-margin lớn nhất
2,49 × 10⁻¹⁴; LIME R² median 0,195 trên bốn mẫu. Một tệp riêng 3 dòng
không cảnh báo không tải TabNet và không chạy giải thích.

LightGBM ghi các khoảng trắng trong tên cột CICIDS thành dấu gạch dưới
([hành vi LightGBM](https://github.com/lightgbm-org/LightGBM/issues/7338)).
Đã sửa kiểm khớp tên theo đúng quy tắc đó, vẫn từ chối tên trùng sau chuẩn
hoá hoặc sai thứ tự. CSV và báo cáo giữ tên cột gốc.

## E6: chất lượng giải thích

Seed lấy mẫu 101, tối đa 4 cảnh báo đã qua gate cho mỗi nhãn thật. Mẫu
**28 cảnh báo** gồm 4 BENIGN báo giả và 4 cho mỗi trong 6 nhóm attack.
Cả bảy nhóm có mẫu; riêng Infiltration chỉ có 11 cảnh báo trong tập test
đã chấm. Đây là mẫu phân tầng cố ý, không đại diện cho tần suất cảnh báo.

Top 5 trong 15 đặc trưng số, 512 dòng background train thật không
resample, 8 donor train/alert. LIME dùng 500 perturbations mỗi lần, ba seed
42/43/44. So top-k với k feature ngẫu nhiên trên cùng donor, dùng điểm raw
margin cho kiểm additivity của SHAP, và điểm xác suất cho kiểm donor
(Attack ở tầng 1; đúng lớp dự đoán ở tầng 2).

| Phương pháp | Đổi top: mean Δ điểm tuyệt đối | Đổi ngẫu nhiên | Chênh lệch ghép cặp |
|---|---:|---:|---:|
| TreeSHAP | 0,768 | 0,548 | +0,220 |
| TabNet Masks | 0,518 | 0,343 | +0,175 |
| LIME | 0,654 | 0,382 | +0,272 |

- Sai số tuyệt đối lớn nhất khi tái dựng raw margin: **5,15 × 10⁻¹⁴**.
- LIME R² median **0,152** trên 84 lượt. Jaccard top-5 giữa các seed:
  trung bình **0,449**; Jaccard với TabNet Masks **0,270**.
- Thay từng cột số có thể phá các quan hệ như tổng byte và số byte của
  luồng con. So sánh donor không chứng minh nhân quả hoặc tạo flow hợp
  lệ. Không có LIME nhóm one-hot cho CICIDS đã chuẩn bị. Đừng dùng LIME
  riêng lẻ làm bằng chứng nguyên nhân.

[Báo cáo tổng hợp E6](results/e6-cicids-pilot.json). Không đăng dữ liệu
cảnh báo từng dòng, ID, hay model. **111 test đạt**.

```sh
python Framework/e6_explanation_audit.py --dataset cicids-2017 \
  --prepared-dir PREPARED_CIC --stage1-dir CIC_STAGE1_SEED42 \
  --e2-root E2_RUNS --out e6-cicids-pilot.json
```

Lệnh E5 giống [hướng dẫn chung](e5-alert-explanations.md), dùng
`--dataset cicids-2017` và CSV đặc trưng đã biến đổi.

Chạy lại E6 mặc định NSL giữ nguyên mẫu, ngưỡng và các chỉ số XAI;
không yêu cầu thời gian chạy giống hệt.
