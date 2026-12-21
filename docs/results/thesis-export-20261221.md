# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `c7dade721f44ffae651d59dbf07061dd751807811f35e25d100f225a88f991ed`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `97852b3052569b7a40067d329212179e4904c45bc57c61d8ce5bdd03f614b2ee`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0aa204c7b56c56fad1fd2f8e760b44bb9ef60467e7916b8f4eb3a681fce2b356`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **24 pages**, SHA-256 `dacc0019b8686315cb0bdb90dcf0702d3966fe9b1f937d4666d22d5df6879d04`; contains an unsigned declaration template, TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `3a02143e2fc64747e9305b541c4d070fc6932962e54024b6162e17f54f6ad453`.
- Verification: PDFKit confirmed page counts and expected cover/declaration/TOC/table-list/figure-list text on pages 1–5. The embedded E1 figure was also visually inspected after rendering its PDF page. Declaration text is an unsigned draft and must be confirmed by the author.
- Scope: these are review exports, not a signed thesis submission or academic approval.
