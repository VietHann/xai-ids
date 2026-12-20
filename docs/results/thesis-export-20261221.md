# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `a1a5ffc113c8f1d1135b1e27010eed7e8681ad005d7593fe8f936aa0674a5768`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `caac048ad35b7327c72d96c61b787ad7677bcd7c901dae7a5b41f479722c4ff3`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0aa204c7b56c56fad1fd2f8e760b44bb9ef60467e7916b8f4eb3a681fce2b356`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **24 pages**, SHA-256 `c446646ad3805bea1562c1c99a9a9b45d01f2faa07df27c2aa38fe5530864a98`; contains an unsigned declaration template, TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `98aaea5bd981d19e6136ea9ea091b1a7610d3f870f06f52078f1215b1a3a84e4`.
- Verification: PDFKit confirmed page counts and expected cover/declaration/TOC/table-list/figure-list text on pages 1–5. The embedded E1 figure was also visually inspected after rendering its PDF page. Declaration text is an unsigned draft and must be confirmed by the author.
- Scope: these are review exports, not a signed thesis submission or academic approval.
