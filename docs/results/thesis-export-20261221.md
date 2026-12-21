# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- The proposal schedule gives final revisions through 08/01/2027, defense submission 11–17/01/2027, and defense Jan–Feb 2027. The review cover and extract therefore use `Hà Nội — 2027`; the title-year should still be checked against PTIT/supervisor instructions before filing.
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `9ef714269c136c22ffc6bf4a8bed246389017f1ad914453995ce59370257ccdd`.
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `dc15abfe50da8d5be4014ccba00344552e2f2fe470f01ccdb78828adaa3953f4`.
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `0fed985043119f430d0b4d038ccfb2aa9d6a59c867ed016656a8fd9129786b3e`.
- Dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`); local export used macOS Times New Roman.
- Cover reference: PTIT's publicly hosted 2026 master's application thesis exemplar, pages i–ii. It is a published exemplar rather than an official blank template.
- Commands:
  - `THESIS_REVIEW_SRC=docs/thesis-draft.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-draft-review.pdf python3 scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md THESIS_REVIEW_OUT=.local/runs/final-delivery-colab-20261220/thesis-extract-review.pdf python3 scripts/export_thesis_review.py`
- `thesis-draft-review.pdf`: 28 pages, SHA-256 `5c0b8e524c9906c5a1e1bcef6c9a4cadbc64276e9ce0ffb51dd31b2449cff4e6`. It contains two review covers, unsigned declaration template, TOC, abbreviation/table/figure lists, introduction, body, references and embedded Figure 3.1.
- `thesis-extract-review.pdf`: 4 pages total (3 content pages), SHA-256 `eed3b86115d3e60a0475698cd911ad909fe11fbc922c60528919fca692309ecb`.
- Verification: Apple PDFKit reports 28 and 4 pages and extracts author/supervisor/year metadata plus the latest software-suite results. The outer cover, inner cover, draft page 24 and extract page 4 were rendered at 2× and visually inspected. The draft remains 28 pages and extract 4 pages. Research figures, tables and citations remain in scope; no signature or academic approval is asserted.
- Software suite text states the full local checkout result at commit `9481270`: 473 passed, 0 skipped, 19 warnings in 71.88 seconds. The source ZIP lacks the prepared local-only SIMARGL artifact and has one skip on its full suite; the package-focused suite on the then-current source archive was 4/4 in 7.12 seconds.
- Scope: review exports only. The author must verify the final date/title template and declaration; supervisors/PTIT must review academic content and required front matter.
