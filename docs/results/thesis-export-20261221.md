# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `175e6235fa1dc0eb6268594061d01c517806e196e259c09f3bd435f03ea8c1f9`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `bd7ef4de89b9e4b514393ff8be225a0f3cc4eadc44b134a1cd8d4738ce85cf11`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `9c241dcabeff20c16c74c86b0923a53bff6e67ee2c5f6ebe7dae6478ea25f6e2`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **24 pages**, SHA-256 `19880f15e8216b3565e03a06c4172a00aba272eecfb84eb6eb65c4d706f7e8c9`; contains outer and inner review covers, an unsigned declaration template, TOC, abbreviation list, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `a1c81a1cad5ca26d38acaafd85b9f2b6d54ed92cae9767de42c44072b532cac5`.
- Verification: PDF page count and extracted text confirmed on both files; review cover pages, declaration, and TOC were rendered and visually inspected. Figure 3.1 remains embedded. Cover content uses confirmed proposal metadata and the pale-green frame/layout of a PTIT 2026 defended project as a visual reference; the institution did not provide a cover template in the handoff inventory. The cover uses a text PTIT placeholder, so authors must check the official template, logo, and all metadata before filing.
- Scope: these are review exports, not a signed thesis submission or academic approval. The author must verify the declaration and sign it; supervisors and PTIT must review the research and required front matter.
