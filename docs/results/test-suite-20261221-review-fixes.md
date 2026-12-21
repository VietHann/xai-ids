# Test suite 21/12/2026 (sau sửa theo đánh giá ngoài)

Lệnh: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
Kết quả: **499 passed, 0 skipped, 21 warnings trong 69,52 giây**.

Gồm: 3 test mới cho E8 (hằng số giao thức, pipeline end-to-end trên dữ liệu tổng hợp nhỏ, FNR = 1 − recall), 6 test cho ánh xạ label của E2 với Normal ở đầu/giữa/cuối (khớp với `stage2.label_map`), và 17 test E7 (đã có trước).
