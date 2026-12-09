# SIMARGL public: LightGBM Stage 1 trên split theo thời gian

Một baseline CPU, seed 42, không phải bảng E1 đầy đủ. Dùng [archive đã
audit](simargl-public-archive.md): 40.263.811 dòng được đọc, không lấy mẫu.
Part 1–2 train, part 3 validation, part 4 test. Dữ liệu public với `LABEL`
chi tiết không được coi là bản sensor CSV bàn giao.

Mỗi tổ hợp **vector top trước scaler và nhãn gộp** giữ một đại diện và lưu
số lần xuất hiện cục bộ. Tập strict loại vector đã thấy ở phần trước mà
không xét nhãn, kể cả nhãn khác. Vector một input nhưng có cả Normal/Attack
được giữ để phản ánh sự mơ hồ và được đếm riêng. Có 12 trường gốc, trong đó
`PROTOCOL_MAP` one-hot, không dùng thời gian, file, IP, port hay ID. Giữ
train tự nhiên sau dedup, không oversample. Fit MaxAbsScaler và one-hot chỉ
trên train; LightGBM early stopping trên strict validation và chọn ngưỡng
theo FPR validation 1%. Không chọn theo test.

Áp đúng một ngưỡng lên ba cách đọc cùng part 4: **strict** (vector mới),
**distinct** (mọi cặp vector/nhãn đã dedup) và **theo dòng** (trọng số là
số lần vector/nhãn xuất hiện). Loại sau cùng có độ lặp rất cao, không phải
hàng triệu quan sát độc lập. Đối chiếu số mẫu với báo cáo audit để tránh
mất dòng hoặc nhầm split.

## Chạy lại

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 LOKY_MAX_CPU_COUNT=2 \
  python RoEduNet-SIMARGL2021/public_forward_stage1.py --archive /path/to/simargl.zip \
    --audit docs/results/simargl-public-archive.json \
    --work /tmp/simargl-forward-private --out /tmp/simargl-forward.json
```

Checkpoint trong `--work` chứa đặc trưng và fingerprint cục bộ; không
đưa lên GitHub. Chỉ công bố báo cáo tổng hợp. Không thử nghiệm trên lưu
lượng live hay cấp phép dùng mô hình để chặn lưu lượng.

## Kết quả trên CPU

Train có 923.449 cặp vector/nhãn phân biệt từ 12.207.873 dòng. Validation
strict có 172.786 Normal và 75 Attack. Ngưỡng cố định 0,0031959794 được
chọn trên đó; early stopping chọn vòng 109. Không đổi ngưỡng sau khi đọc
test. Tỷ lệ dưới đây theo đơn vị mẫu của từng hàng.

| Tập | FPR (FP/Normal) | FNR (FN/Attack) |
|---|---:|---:|
| Validation strict | 0,9995% (1.727/172.786) | 26,67% (20/75) |
| Test strict, vector chưa thấy | **1,1975%** (2.077/173.450) | **76,92%** (30/39) |
| Test distinct, mọi cặp vector/nhãn | 2,5739% (6.415/249.228) | 60,00% (39/65) |
| Test theo 26.725.246 dòng nguồn | **95,3119%** (24.805.940/26.026.075) | 0,0127% (89/699.171) |

Trong test strict, **chỉ 9/39** vector có nhãn Attack bị phát hiện; cùng
lúc có **2.077 báo giả**. Test theo dòng cho recall gần 100% nhưng đi kèm
FPR hơn 95%; số dòng lặp lại làm thay đổi mạnh cách nhìn kết quả. Không
dùng recall đơn lẻ để kết luận. Có 2.520 vector mang cả hai nhãn nhị phân
trong train, 30 ở validation strict và 13 ở test strict. Đây là mâu thuẫn
trong không gian đặc trưng được chọn, không tự xác định nhãn nào sai.

Attack ở cả validation và test chỉ là **Port Scanning**; không đo chuyển
ngày cho DoS. 39 vector attack mới trong một part không đủ để suy rộng
sang phiên/ngày khác. Baseline vượt ngân sách test 1% ngay cả sau lọc
vector đã thấy. Xem [JSON tổng hợp](results/simargl-forward-stage1.json)
cho confusion counts, ROC-AUC/AP và phiên bản. **109 test đạt**.

Chạy lại từ checkpoint cục bộ cho ngưỡng và toàn bộ chỉ số giống hệt
(không tính thời gian chạy).
