# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `a5185815cc97a403b771095b1f30852391a47f0d7470af195cadd5cfd34ba46a`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `caac048ad35b7327c72d96c61b787ad7677bcd7c901dae7a5b41f479722c4ff3`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0aa204c7b56c56fad1fd2f8e760b44bb9ef60467e7916b8f4eb3a681fce2b356`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **23 pages**, SHA-256 `46685db64cd508dcadc836c0c75469f52b67183f728c08079bd607e4d180d8b1`; contains TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `f3f4ef81c5e3142f3c2dc4ed3c91d23318b27ec61b3db557b125e92ac5a467df`.
- Verification: PDFKit confirmed page counts and expected cover/TOC/table-list/figure-list text on pages 1–4. The embedded E1 figure was also visually inspected after rendering its PDF page.
- Scope: these are review exports, not a signed thesis submission or academic approval.
