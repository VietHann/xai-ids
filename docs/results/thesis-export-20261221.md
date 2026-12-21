# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `5a99e4c3b804163ec913516739070fe016591e4f70e649982af52cf6bdfbf02d`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `97852b3052569b7a40067d329212179e4904c45bc57c61d8ce5bdd03f614b2ee`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `6721076bfe4f258e40b96b88b9acef5c958d281fab83314874a01cbd63401ff8`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **24 pages**, SHA-256 `177cbb74eef2bb366115d50e42883a392921eef717d8eb5d0a8b09df79b2b616`; contains outer and inner review covers, an unsigned declaration template, TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `7285dd8ad9e29014161a690b3352e36b93cface7664be08aa9053fea7a496988`.
- Verification: PDF page count and extracted text confirmed on both files; review cover pages, declaration, and TOC were rendered and visually inspected. Figure 3.1 remains embedded. Cover content uses confirmed proposal metadata and the layout of a PTIT 2026 defended project as a visual reference; the institution did not provide a cover template in the handoff inventory. The cover uses a text PTIT placeholder, so authors must check the official template, logo, and all metadata before filing.
- Scope: these are review exports, not a signed thesis submission or academic approval. The author must verify the declaration and sign it; supervisors and PTIT must review the research and required front matter.
