# Test suite 21/12/2026 (sau sửa theo đánh giá ngoài)

Lệnh: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
Kết quả: **499 passed, 0 skipped, 21 warnings trong 69,52 giây**.

Gồm: 9 test mới cho E8 (pipeline end-to-end trên dữ liệu tổng hợp nhỏ, và FNR = 1 − recall), 14 test cho ánh xạ label của E2 với Normal ở đầu/giữa/cuối, và 17 test E7 (đã có trước).
