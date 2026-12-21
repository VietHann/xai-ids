# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `44385ae1151ab972bde1696cb5659235ff959e93a96e8258ba47f6f25b037e32`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `a7eaf017d98f9c4f8b40ab5c4e7c92dab2fc7c7e72af1aecdef4db99aedc1794`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0aa204c7b56c56fad1fd2f8e760b44bb9ef60467e7916b8f4eb3a681fce2b356`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **24 pages**, SHA-256 `5d5b7bd9b9a74b5c68dcb506defb13398bbedfef3fd493874c59ced0784f13d3`; contains an unsigned declaration template, TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `3369e6961b3c78506ceb0d4a6646f95bf6505cd0145374928e22399140b606f9`.
- Verification: PDFKit confirmed page counts and expected cover/declaration/TOC/table-list/figure-list text on pages 1–5. The embedded E1 figure was also visually inspected after rendering its PDF page. Declaration text is an unsigned draft and must be confirmed by the author.
- Scope: these are review exports, not a signed thesis submission or academic approval.
