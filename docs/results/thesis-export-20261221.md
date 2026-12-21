# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `a625c10c59958b5fb1d187c7f543868fe7944159ad6e94735eb1aa179fcb91dd`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `a754b2b98f2f49bee0f6954f0d299d57bfec95a4d7b9983db758992a4e7a289d`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0aa204c7b56c56fad1fd2f8e760b44bb9ef60467e7916b8f4eb3a681fce2b356`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **24 pages**, SHA-256 `856532f8e3edb1b24181eb1d9e741a55978dd355acc313fc4468ca0115c851f5`; contains an unsigned declaration template, TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `d98fbd1064437606e0e4015c9bc7175eee1f7aa9831da18f3bdd65cebf820961`.
- Verification: PDFKit confirmed page counts and expected cover/declaration/TOC/table-list/figure-list text on pages 1–5. The embedded E1 figure was also visually inspected after rendering its PDF page. Declaration text is an unsigned draft and must be confirmed by the author.
- Scope: these are review exports, not a signed thesis submission or academic approval.
