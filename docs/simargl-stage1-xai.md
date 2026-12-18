# SIMARGL public: TreeSHAP cho cảnh báo tầng 1

**Cập nhật phạm vi:** trang này ghi pilot 18 alert trên strict holdout. Census
E5 mới hơn giải thích toàn bộ alert qua gate của 5 seed trên split E1
SIMARGL2021 public-LABEL nằm ở [báo cáo E5 SIMARGL grouped-vector hiện hành](e5-simargl-public-grouped-vector.md) (các kết quả curation cũ ở `e5-simargl-public.md` là lịch sử);
census đó không thay strict holdout và không bổ sung DoS cho validation/test
strict.

Pilot E5/E6 **chỉ tầng 1** theo phạm vi SIMARGL. Giữ [LightGBM, tập test
strict và ngưỡng baseline](simargl-forward-stage1.md). CLI train lại với
cùng pipeline, đối chiếu dữ liệu, cấu hình, ngưỡng và toàn bộ báo cáo
baseline trước khi giải thích. Nếu lệch, luồng XAI dừng. Chỉ bỏ qua meta
thời gian và hash phiên bản script khi so parity.

Lấy tối đa 9 cảnh báo đúng và 9 báo giả từ strict test với seed 101.
TreeSHAP giải thích **raw margin** nhị phân. JSON ghi tổng có dấu theo
nhóm top, tổng phần còn lại và sai số tái dựng. Kiểm donor top-5 so với
5 nhóm ngẫu nhiên: cùng donor train, thay nguyên nhóm one-hot protocol,
không khẳng định vector lai là một flow hợp lệ. So sánh thay đổi điểm
Attack, không quy thành nguyên nhân. Không chạy TabNet và không suy diễn
giải thích cho mẫu bị gate bỏ sót.

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 LOKY_MAX_CPU_COUNT=2 \
  python RoEduNet-SIMARGL2021/public_forward_stage1.py \
    --archive /path/to/simargl.zip --audit docs/results/simargl-public-archive.json \
    --work /tmp/simargl-xai-cache --out /tmp/simargl-xai-replay.json \
    --reference-report docs/results/simargl-forward-stage1.json \
    --explain-dir /tmp/simargl-private-demo
```

Đặt thư mục checkpoint mới nếu runner có hash khác lượt trước. Giữ
`private-alerts.json`/`private-alerts.html` và cache cục bộ, không đưa
lên GitHub. Chỉ số aggregate mới được công bố. Đây là thử nghiệm offline
trên CSV benchmark, không trích xuất đặc trưng từ lưu lượng thực.

## Kết quả kiểm

- Baseline train lại khớp chính xác ngưỡng và các kết quả test đã công bố.
  Trong strict test, gate phát hiện **9/39** mẫu Port Scanning và đưa ra
  **2.077** báo giả; vẫn bỏ sót 30 mẫu. Pilot lấy toàn bộ 9 cảnh báo
  đúng và 9 báo giả có seed, không đại diện cho phân bố cảnh báo.
- **18/18** bản giải thích có JSON và HTML hợp lệ. Tổng điểm có dấu theo
  top-5 nhóm + phần còn lại + baseline khớp raw margin với sai số lớn
  nhất **4,44 × 10⁻¹⁵**.
- Điểm Attack đổi trung bình **0,0816** khi thay top-5, so với **0,0720**
  khi thay 5 nhóm ngẫu nhiên. Chênh lệch ghép cặp trung bình **+0,0096**
  (median **+0,0016**); mức chênh nhỏ trên pilot. Đẳng thức SHAP cho thấy
  lời giải thích cộng đúng đầu ra, không chứng minh tính hữu ích hay
  khả năng phát hiện.
- **114 test đạt**. [Số liệu tổng hợp](results/simargl-stage1-xai.json).
  Chưa kiểm stability của phương pháp ngẫu nhiên hay seed mô hình khác;
  không tuyên bố hoàn tất P5/P6.
