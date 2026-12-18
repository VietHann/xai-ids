# E6 · SIMARGL2021 grouped-vector Stage 1

**Trạng thái: hoàn tất 90 anchor × 5 model seed.** Đây là kết quả Stage 1 theo thiết kế SIMARGL gốc, dùng E1 LightGBM cùng split grouped-vector đã xác minh. Không chạy Stage 2 SIMARGL vì ngoài scope gốc.

## Protocol

Chọn 30 anchor mỗi lớp thật trên test (Normal, DoS, Port Scanning), dùng 24 hàng validation thật làm lân cận cho mỗi anchor và tối đa 8.192 vector validation làm pool. LIME giải thích `P(Attack)`; fidelity được đo trên các điểm validation lân cận thật. TreeSHAP được so về top-5, độ ổn định và additivity. Năm mô hình LightGBM được refit từ split E1; mỗi receipt refit và kết quả đều ràng buộc bằng hash với manifest E1, input split và source snapshot.

| Chỉ số LIME | Mean ± SD giữa 5 seed |
|---|---:|
| MAE trên neighbor thật | 0,6402 ± 0,0262 |
| Baseline hằng | 0,07523 ± 0,00321 |
| LIME advantage (baseline MAE − LIME MAE) | −0,5649 ± 0,0246 |
| Synthetic-neighborhood fit R² | 0,0947 ± 0,0235 |
| Top-5 Jaccard LIME/TreeSHAP | 0,3597 ± 0,0032 |
| LIME top-5 Jaccard giữa seed | 0,4383 ± 0,0451 |
| LIME latency | 115,77 ± 2,96 ms/anchor |
| TreeSHAP latency | 3,91 ± 0,35 ms/anchor |
| TreeSHAP additivity error tối đa | 1,23×10⁻¹³ |

LIME kém baseline hằng rõ rệt trên neighbor thật. Kết quả này là bằng chứng âm tính trực tiếp đối với chất lượng local surrogate trong cấu hình đã đo. Top-feature deletion score-change vượt 20 random replacements trung bình ở k=1/3/5 lần lượt **+0,457/+0,357/+0,225** cho LIME và **+0,489/+0,419/+0,256** cho TreeSHAP. Đây là độ nhạy của model với median/mode feature replacement; phép thay có thể tạo hybrid flow, nên không xác nhận operational faithfulness hay quan hệ nhân quả.

## Giới hạn và lưu ý provenance

Split E1 là random grouped-vector split, không phải holdout capture/session/time. Anchor lấy từ test đã dùng trong E1; validation neighbors cũng là split đã dùng để phát triển/chọn threshold. Chỉ có 415 Port Scanning test pairs, nên 30 anchor lớp này là toàn bộ mẫu chọn được từ support nhỏ.

`result.json` giữ nguyên hash của lần chạy. Các trường mô tả `test_scope` và `limitations` trong file vẫn mang chuỗi cũ nói về “full-archive label-conflict curation”. Trường này không khớp protocol thực tế: SHA của bảy prepared inputs, E1 manifest và mọi refit receipt khớp chính xác grouped-vector E1, trong đó 2.773 conflict groups được giữ trong partition. Không sửa JSON để tránh làm sai artifact receipt; đây là lỗi metadata văn bản được ghi công khai tại đây. Các trường hashes và receipt quyết định provenance.

## Bằng chứng

- [Kết quả E1 grouped-vector](simargl-public-grouped-vector.md)
- [Result JSON](results/e6-stage1-simargl-grouped-vector/result.json)
- [Refit manifest, năm seed receipts, artifact receipt](results/e6-stage1-simargl-grouped-vector/)
- [Packer/verifier](../scripts/package_e6_simargl_grouped.py)
