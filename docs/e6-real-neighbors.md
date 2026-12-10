# E6: LIME có bám theo TabNet trên các bản ghi mạng thật không?

Pilot E6 cũ đo R² của LIME trong lân cận *do chính LIME sinh ra*. Ở đây
điểm kiểm là xác suất TabNet trên **các bản ghi validation thật, không thay
giá trị cột**. So với đối chứng rất đơn giản: luôn trả xác suất TabNet tại
chính cảnh báo đang giải thích. Phép kiểm này chỉ đo độ trung thành cục bộ
của giải thích Stage 2, không đo phát hiện xâm nhập, nguyên nhân hay khả năng
giảm báo giả.

**Kết luận cho demo:** trên mẫu phân tầng này, LIME thường có sai số lớn
hơn đối chứng hằng ở cả năm seed model trên cả hai tập. Gộp nhóm one-hot
giảm MAE trung bình ở NSL nhưng chưa vượt đối chứng. Vì vậy không dùng
điểm LIME thay xác suất TabNet, không diễn giải nó như nguyên nhân; cho
người xem thấy rõ đây là xấp xỉ cục bộ. Không suy ra LIME luôn kém:
riêng các mẫu U2R và Infiltration có lợi thế trung bình dương, mỗi nhóm
chỉ sáu cảnh báo.

## Cách chạy và cách tính

- Giữ nguyên Stage 1 seed 42 và ngưỡng chọn trên validation (ngân sách
  1%). Từ các dòng test đã qua gate, lấy ngẫu nhiên cố định tối đa sáu dòng
  mỗi nhãn thật (seed 101): **30 NSL-KDD**, **42 CICIDS-2017**; trong đó
  mỗi tập có 6 cảnh báo giả. NSL là KDDTest+ chính thức; CICIDS là split
  theo dòng, **không** phải giữ ngày hay kiểm chuyển nguồn 2018.
- Giữ nguyên cùng các cảnh báo, các neighbor và 512 dòng train thật làm
  background cho năm model Stage 2 TabNet k-Means SMOTE (seed 42–46, không
  train lại). Khớp fingerprint split, thứ tự cột/nhãn, điểm routing và
  kiểm điểm model nạp lại trên các test anchor có nhãn thật là Attack so
  với output E2 đã lưu. Lớp mục tiêu là lớp attack mà mỗi model thực sự
  dự đoán tại anchor (JSON có support/MAE theo cả nhãn thật và lớp đích, kể cả lớp đích không được chọn); không đổi lớp khi đánh giá các neighbor.
- Chọn tối đa 8.192 validation rows đã qua cùng gate, không dùng nhãn
  hay điểm Stage 2 để chọn; khử trùng vector trong pool, loại vector bằng
  anchor, lấy 24 vector gần nhất. Khoảng cách là trung bình đóng góp theo
  **nhóm**: categorical khớp/không khớp; số học dùng độ lệch tuyệt đối
  chia IQR của background train (khi IQR=0 dùng miền biến thiên, rồi 1),
  chặn từng giá trị ở 1. Thứ tự tie là thứ tự pool đã xáo theo seed cố định.
  Khoảng cách không chứng minh sự gần gũi nghiệp vụ; cùng một neighbor có
  thể được dùng ở nhiều cảnh báo. Validation từng tham gia chọn mô hình;
  không coi các neighbor là một nguồn dữ liệu hoàn toàn độc lập.
- LIME dùng 3 seed (42–44), 500 perturbation/fit, top-5. **Chỉ bộ đánh giá**
  không tạo record lai. LIME thường vẫn fit trên mẫu nhân tạo; grouped LIME
  NSL gộp ba nhóm one-hot protocol/service/flag khi fit rồi mở lại đúng schema.
  Điều này không đảm bảo ràng buộc liên trường. CICIDS có 15 cột số, không
  có biến thể grouped. Tính lại output surrogate từ đúng intercept, trọng
  số và bin/category của LIME, kiểm khớp local prediction tại anchor;
  không ép output vào [0,1] để che sai số.
- MAE là sai số xác suất tuyệt đối, không phải phần trăm dự báo sai. Mỗi
  anchor lấy trung bình qua 24 neighbor, rồi qua 3 explainer seed, các
  anchor và cuối cùng 5 model seed với trọng số bằng nhau. **Lợi thế =
  MAE đối chứng − MAE LIME**, dương là LIME tốt hơn. Khoảng trong ngoặc
  là min–max của *trung bình theo model seed*, không phải khoảng tin cậy.
  Các cảnh báo được cân bằng theo lớp, không đại diện tần suất thực tế.

## Kết quả

| Dataset / LIME | MAE LIME | MAE đối chứng | Lợi thế (min–max) | Jaccard qua seed LIME | Jaccard với masks |
|---|---:|---:|---:|---:|---:|
| nsl-kdd / grouped | 0,364 | 0,308 | -0,056 (-0,098 đến 0,053) | 0,408 | 0,219 |
| nsl-kdd / standard | 0,407 | 0,308 | -0,099 (-0,138 đến -0,007) | 0,595 | 0,268 |
| cicids-2017 / standard | 0,453 | 0,139 | -0,314 (-0,368 đến -0,225) | 0,475 | 0,330 |

Jaccard đo giao/hợp các nhóm top-k; không so dấu với masks vô hướng. Dưới
đây chỉ so **các cặp model có cùng lớp đích trên cùng anchor**, dùng seed
LIME đầu tiên để không trộn nhiễu từ hai nguồn. Thời gian là mean giải
thích một dòng, CPU một thread, không bao gồm load/đọc dữ liệu, không phải SLA.

| Dataset / LIME | Cặp cùng đích / mọi cặp | Jaccard qua model seed | Latency | R² fit nội bộ (mean) | Warnings khi fit |
|---|---:|---:|---:|---:|---:|
| nsl-kdd / grouped | 219/300 | 0,195 | 191 ms | 0,177 | 40 |
| nsl-kdd / standard | 219/300 | 0,329 | 544 ms | 0,247 | 59 |
| cicids-2017 / standard | 338/420 | 0,355 | 66 ms | 0,172 | 0 |

| Dataset / LIME | Lợi thế theo nhãn thật (mỗi nhãn 6 test anchor) |
|---|---|
| nsl-kdd / grouped | DoS: -0,069 ; Normal: -0,176 ; Probe: -0,095 ; R2L: -0,191 ; U2R: 0,249 |
| nsl-kdd / standard | DoS: -0,155 ; Normal: -0,225 ; Probe: -0,119 ; R2L: -0,222 ; U2R: 0,226 |
| cicids-2017 / standard | BENIGN: -0,235 ; Bot: -0,297 ; Brute Force: -0,465 ; DoS/DDoS: -0,492 ; Infiltration: 0,198 ; PortScan: -0,367 ; Web Attack: -0,542 |

### Độ nhạy với vector trùng qua split

Đối chiếu **giá trị vector đầu vào chính xác** trong train gốc, không so ID:
giữ anchor chưa từng xuất hiện trong train và chỉ giữ các neighbor chưa từng
xuất hiện trong train cho kiểm phụ dưới đây. Số lượt neighbor không phải số
quan sát độc lập: một vector có thể phục vụ nhiều anchor. Đây không phải
chứng minh hoặc loại trừ rò rỉ theo capture/session.

| Dataset / LIME | Anchor gặp trong train / tổng | Neighbor khác nhau gặp trong train / tổng | Anchor / lượt neighbor còn lại | Lợi thế trên tập phụ |
|---|---:|---:|---:|---:|
| nsl-kdd / grouped | 2/30 | 3/469 | 28 / 667 | -0,038 |
| nsl-kdd / standard | 2/30 | 3/469 | 28 / 667 | -0,078 |
| cicids-2017 / standard | 2/42 | 61/679 | 40 / 917 | -0,313 |

- **nsl-kdd / grouped:** trong 95/150 cặp anchor–model, đối chứng hằng có MAE thấp hơn LIME (sau lấy trung bình 3 seed LIME).
- **nsl-kdd / standard:** trong 98/150 cặp anchor–model, đối chứng hằng có MAE thấp hơn LIME (sau lấy trung bình 3 seed LIME).
- **cicids-2017 / standard:** trong 177/210 cặp anchor–model, đối chứng hằng có MAE thấp hơn LIME (sau lấy trung bình 3 seed LIME).

**Giới hạn:** không gộp hơn một nghìn lượt fit thành hơn một nghìn cảnh
báo độc lập. JSON giữ support thật theo lớp, theo model và số warning
theo loại (đặc biệt các cảnh báo điều kiện số của Ridge trên NSL). Báo giả
không có “loại tấn công đúng”; chỉ so surrogate với hàm model, không gán
nhãn attack thật. Không dùng điểm test ở đây để sửa ngưỡng hay tinh chỉnh
cấu hình rồi báo như holdout mới. Chưa chốt E6 cho SIMARGL hoặc tất cả
phương pháp Stage 1/2, và không có đánh giá chuyên gia SOC.

[Báo cáo NSL](results/e6-real-neighbors-nsl-kdd.json) ·
[Báo cáo CICIDS](results/e6-real-neighbors-cicids-2017.json).
Chỉ lưu thống kê và fingerprint artifact, không lưu ID cảnh báo, vector
từng dòng hay trọng số model.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python Framework/e6_real_neighbors.py --dataset nsl-kdd \
  --prepared-dir PREPARED_NSL --stage1-dir NSL_STAGE1_SEED42 \
  --e2-root E2_RUNS --out nsl-real-neighbors.json
# Dùng --dataset cicids-2017 và đúng prepared/stage1 CICIDS cho bộ thứ hai.
```
