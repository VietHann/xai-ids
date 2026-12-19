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

`result.json` gốc được giữ nguyên byte-for-byte để bảo toàn artifact run. Hai trường mô tả của nó từng nhầm ghi “full-archive label-conflict curation”, không khớp protocol đã chạy. Bản [metadata-corrected JSON](results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json) chỉ sửa `test_scope` và phần tử cuối `limitations`; [receipt hiệu chỉnh](results/e6-stage1-simargl-grouped-vector/metadata-correction-receipt.json) ràng buộc SHA-256 trước/sau và xác nhận hash của toàn bộ nội dung còn lại không đổi. Report aggregate dùng bản corrected. Input hashes, E1 manifest, năm refit receipt và metric values không bị sửa; protocol vẫn là random grouped-vector, không phải capture/session holdout.

## Bằng chứng

- [Kết quả E1 grouped-vector](simargl-public-grouped-vector.md)
- [Result JSON](results/e6-stage1-simargl-grouped-vector/result.json)
- [Metadata-corrected copy and receipt](results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json) · [correction code](../scripts/correct_e6_simargl_metadata.py)
- [Refit manifest, năm seed receipts, artifact receipt](results/e6-stage1-simargl-grouped-vector/)
- [Packer/verifier](../scripts/package_e6_simargl_grouped.py)
