# Receipt: PTIT thesis review exports

- Date: 2026-12-22 (Asia/Ho_Chi_Minh).
- Replaces [the 21/12 export](thesis-export-20261221.md): the E2-E4 numbers now come from the [22/12 replay](colab-full-replay-20261222.md). Cover, declaration and schedule notes there still apply.
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `f5dcca778cf92d69f83547703b860817816738a4b7961ac74f0087f6d4af52d7`.
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `eb9effda0863b66c5339cab2448d3ca313b57440c5180f2210ae0e939c4ab25b`.
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `65f40c0f34aee9cf9639a7fbd46099fafb73080cb5c81c11ebc594f5095ec9a7`.
- Dependencies pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`); local export used macOS Times New Roman.
- Commands:
  - `python3 scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md python3 scripts/export_thesis_review.py`
- `thesis-draft-review.pdf`: 31 pages, SHA-256 `bad98b256cbf17d357c6daeb64ced9cf844d587bfe69f7a5483def38187d096d`.
- `thesis-extract-review.pdf`: 4 pages, SHA-256 `b704469fa4c37c95c858feb74bc803e0c78fd821997bb42235d52a04967f2caf`.
- Visual check: pages rendered with PDFKit; the table page with Bảng 3.2/3.2a, the software-test page and one extract page were read.
- Scope: review exports only. No signature or academic approval is asserted.
