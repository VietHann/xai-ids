# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh)
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `572311099254c2fa4c082934218b541055def20b1cbaef8f2f752f74ef8b44d5`
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `ab1e65cebab1212d01f7d59d39c835d03e814d04b1f7552408550fed2f3a0661`
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `a67dda1c41c4136c37f20a53d9e4e108bab7a25c84cb11de04dd6efc0cae2f43`
- Python dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`). Fonts use macOS Times New Roman for this local PTIT review export.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python scripts/export_thesis_review.py`
- Output `thesis-draft-review.pdf`: **27 pages**, SHA-256 `d8771b08a7ec97ef1e3eb44bc041572238b24e9217cd680cb5422694121f15b2`; contains outer and inner review covers, an unsigned declaration template, TOC, abbreviation list, a separate introduction, five table entries, one figure entry, and embedded Figure 3.1. Captions use 12 pt bold centered styling.
- Output `thesis-extract-review.pdf`: **4 pages total**, including three content pages; SHA-256 `4feaec6a9ea54abafd8624013e18ab57cd0a69d7df44a3b0afe9bb5fe25d1596`.
- Verification: PDFKit confirms 27 and 4 pages respectively; extracted text confirms the introduction and generated contents entry/page, and the review covers, declaration and contents. The introduction page was rendered and visually inspected. A source audit found bibliography entries 1–45 continuous, every entry cited, and every numeric in-text citation mapped to an entry. Figure 3.1 remains embedded. Cover content uses confirmed proposal metadata and the pale-green frame/layout of a PTIT 2026 defended project as a visual reference; the institution did not provide a cover template in the handoff inventory. The logo image is sourced from PTIT’s official brand-identity page and stored at `docs/assets/ptit-logo-official.jpg` (SHA-256 `06a7737543211fccf779f93e4b1986ac0642ef49245f139fa269ec365f7600b7`). Authors must still check the official cover template and all metadata before filing.
- Scope: these are review exports, not a signed thesis submission or academic approval. The author must verify the declaration and sign it; supervisors and PTIT must review the research and required front matter.
