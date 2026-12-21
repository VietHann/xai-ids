# Test suite 21/12/2026 (sau E7)

Lệnh: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
Kết quả: **490 passed, 0 skipped, 19 warnings trong 54,13 giây**.

Ghi chú: chạy trên image `xai-ids:core` thất bại ở thu thập test vì thiếu `scapy` (test packetization cần image `packet`). Đây là hành vi đã ghi trong `scripts/local.sh`, không phải lỗi code.
Gồm 17 test mới cho ánh xạ nhãn E7 ([tests/test_e7_fine_cicids.py](../../tests/test_e7_fine_cicids.py)).
