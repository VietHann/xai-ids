# CICIDS2017 improved → CICIDS2018 improved: kết quả đủ 10 ngày

**Trên 63.195.145 dòng CICIDS2018, cổng LightGBM báo giả 0,0345% nhưng bỏ sót 97,0894% mẫu tấn công.** Đây là phép kiểm chuyển nguồn bổ sung cho tầng 1, không phải E1 trên split CICIDS2017 của đề án hay phép đo hai tầng.

## Mô hình và ranh giới kiểm thử

- LightGBM seed 42, 7 đặc trưng, 71 cây. Huấn luyện trên 1.552.419 dòng từ thứ Hai đến thứ Năm của CICIDS2017 **improved**; hiệu chỉnh trên 547.557 dòng thứ Sáu. Với chính sách FPR ≤ 1% trên validation, điểm cắt là `0.8671401323482899` (quyết định Attack khi điểm ≥ ngưỡng). Validation có 47 FP / 292.611 Normal và 159.814 FN / 254.946 Attack.
- Khóa mô hình, tập vector đối chiếu, thứ tự đặc trưng và điểm cắt trước khi chấm bất kỳ ngày 2018 nào. Chỉ dùng kho improved chính thức của nhóm tác giả. Mười CSV được chấm đến cuối, kiểm CRC-32 và đối chiếu số dòng cùng từng nhóm nhãn với manifest. Không loại mẫu trong phép tính chính.
- Quy ước chính: BENIGN và nhãn Attempted là Normal; còn lại là Attack theo danh sách nhãn khóa trước. Các tỷ lệ gộp tính từ tổng số đếm, không phải trung bình tỷ lệ của 10 ngày. Đơn vị phân tích là dòng flow, không phải số sự cố độc lập.

## Kết quả chính theo ngày

| Ngày (2018) | Dòng | FP / Normal | FPR | FN / Attack | FNR | CRC-32 |
|---|---:|---:|---:|---:|---:|---|
| 14/02 | 5.898.350 | 1.566 / 5.804.153 | 0,0270% | 405 / 94.197 | 0,4299% | `af553b82` |
| 15/02 | 5.410.102 | 839 / 5.379.052 | 0,0156% | 22.920 / 31.050 | 73,8164% | `8aec59d2` |
| 16/02 | 7.390.266 | 866 / 5.587.106 | 0,0155% | 1.803.022 / 1.803.160 | 99,9923% | `e9afc9aa` |
| 20/02 | 6.054.702 | 2.099 / 5.764.577 | 0,0364% | 290.125 / 290.125 | 100,0000% | `e0a48bbb` |
| 21/02 | 6.962.593 | 1.348 / 5.878.570 | 0,0229% | 1.084.023 / 1.084.023 | 100,0000% | `d485a089` |
| 22/02 | 6.071.153 | 942 / 6.071.028 | 0,0155% | 60 / 125 | 48,0000% | `41f6b62e` |
| 23/02 | 5.976.481 | 3.429 / 5.976.323 | 0,0574% | 98 / 158 | 62,0253% | `04bf895f` |
| 28/02 | 6.568.726 | 5.989 / 6.518.897 | 0,0919% | 49.382 / 49.829 | 99,1029% | `2d1fc1d0` |
| 01/03 | 6.551.401 | 1.503 / 6.511.567 | 0,0231% | 39.564 / 39.834 | 99,3222% | `c7b771ed` |
| 02/03 | 6.311.371 | 1.983 / 6.168.450 | 0,0321% | 142.921 / 142.921 | 100,0000% | `1ddc33bc` |
| **Gộp 10 ngày** | 63.195.145 | 20.564 / 59.659.723 | 0,0345% | 3.432.520 / 3.535.422 | 97,0894% |  |

## Kiểm tra độ nhạy trên cùng kết quả dự đoán

| Tập đánh giá | Dòng | FP / Normal | FPR | FN / Attack | FNR |
|---|---:|---:|---:|---:|---:|
| Tất cả | 63.195.145 | 20.564 / 59.659.723 | 0,0345% | 3.432.520 / 3.535.422 | 97,0894% |
| Loại nhãn Attempted | 62.888.908 | 20.507 / 59.353.486 | 0,0346% | 3.432.520 / 3.535.422 | 97,0894% |
| Chỉ vector chưa thấy ở 2017 | 37.652.565 | 20.515 / 34.208.685 | 0,0600% | 3.344.683 / 3.443.880 | 97,1196% |

Hai hàng kiểm độ nhạy loại mẫu **riêng rẽ**, không áp hai bộ lọc nối tiếp. “Chưa thấy” nghĩa là không khớp chính xác vector 7 đặc trưng ở bất kỳ dòng train hoặc validation 2017 nào, không đồng nghĩa capture hoặc hành vi độc lập. Khi loại Attempted, số Attack giữ nguyên theo chính sách nhãn đã khóa.

## Diễn giải và cách kiểm lại

Ngày 14/02 mô hình phát hiện phần lớn Attack; ngược lại, ba ngày 20/02, 21/02 và 02/03 đều không phát hiện được mẫu Attack nào, dù vẫn có cảnh báo giả. Tỷ lệ báo giả thấp trên 10 ngày không chứng minh khả năng phát hiện tốt. Tầng 2 và bộ giải thích không nhận được một dòng đã bị cổng bỏ qua. Các đếm trên benchmark này không phải cam kết cho traffic live. Không chọn lại ngưỡng theo các kết quả vừa quan sát rồi gọi đó là kiểm định mới.

- [Runbook và lệnh hiệu chỉnh, chấm, gộp](cicids-improved-transfer-run.md) · [Nguồn và giao thức](cicids-cross-source-protocol.md) · [Kho dữ liệu improved chính thức](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/).
- [JSON tổng hợp 10 ngày](results/cicids-improved-transfer-full.json) ghi TN/FP/FN/TP, support, tỷ lệ và số dòng có vector trùng ở nguồn 2017 theo các cờ xung đột nhãn. Số đếm trùng là dòng 2018 có vector đối chiếu tương ứng ở nguồn 2017; không phải thống kê tất cả xung đột nội bộ 2018.
- SHA-256 khóa mô hình: `1f20501ac94aa6e56b8cb4c77919af6d75719ce2cedf2163878dc803eb5924b0`. SHA-256 JSON tổng hợp: `03f9aaddc131107e02d675dcc5fa156710ab689182c1ca03752664fec119353a`. Không công bố bản ghi flow, checkpoint hay mô hình.
