# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `d6756d7e96994e9d50aa9a62385e9c514e1c4e5c93eccb3e44235c8a4a2db48c`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `de2b89f323ec5b83c5f95d1a98cec8b9692adc77fac6b5fcd7801fa9f29dca3e`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0aa204c7b56c56fad1fd2f8e760b44bb9ef60467e7916b8f4eb3a681fce2b356`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **23 pages**, SHA-256 `5737c0f42fdc79fc710a487eec13682c6da0ad25b9490dcaad40454f57204287`; contains TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `5e87192a22651ec1cfd6b12dc0a83d518856805a65e66e323ee7a51c4da78eb6`.
- Verification: PDFKit confirmed page counts and expected cover/TOC/table-list/figure-list text on pages 1–4. The embedded E1 figure was also visually inspected after rendering its PDF page.
- Scope: these are review exports, not a signed thesis submission or academic approval.
