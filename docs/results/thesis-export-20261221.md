# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `d6756d7e96994e9d50aa9a62385e9c514e1c4e5c93eccb3e44235c8a4a2db48c`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `de2b89f323ec5b83c5f95d1a98cec8b9692adc77fac6b5fcd7801fa9f29dca3e`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `e51b5d0fe17298691fbb158e97f2211dadd849dd7b65e0a3520274b0137ec7f7`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **23 pages**, SHA-256 `60d1fce6adf3256e403aa9d442a091897769dbc3d50b8c6b72a7685fbcc45d55`; contains TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `f1678a4020ed9d68e7dacabfc6dfe9c065cf6336de6aef5cd7a6a957a91fe2e5`.
- Verification: PDFKit confirmed page counts and expected cover/TOC/table-list/figure-list text on pages 1–4. The embedded E1 figure was also visually inspected after rendering its PDF page.
- Scope: these are review exports, not a signed thesis submission or academic approval.
