# Receipt: PTIT thesis review exports

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- The proposal schedule gives final revisions through 08/01/2027, defense submission 11–17/01/2027, and defense Jan–Feb 2027. The review cover and extract therefore use `Hà Nội — 2027`; the title-year should still be checked against PTIT/supervisor instructions before filing.
- Source Markdown: `docs/thesis-draft.md`, SHA-256 `35113ee463f57691ad1ad7181f4e00a7e591b4fcfc33e564f4430b0fc91fae87`.
- Extract Markdown: `docs/thesis-extract.md`, SHA-256 `145c9007af8d85a582bd6aeff898cf09111896677a2204eddc6d8f80c730a626`.
- Exporter: `scripts/export_thesis_review.py`, SHA-256 `d6ef36631d33690bddd4cddb4f1098c02f1a5ef4792c8b566321ef73ad0b51ee`.
- Dependencies are pinned in `requirements-docs.txt` (`mistune==3.3.4`, `reportlab==4.5.1`); local export used macOS Times New Roman.
- Cover reference: PTIT's publicly hosted 2026 master's application thesis exemplar, pages i–ii. It is a published exemplar rather than an official blank template.
- Commands (with `THESIS_REVIEW_OUT` unset; output path selected by source Markdown):
  - `python3 scripts/export_thesis_review.py`
  - `THESIS_REVIEW_SRC=docs/thesis-extract.md python3 scripts/export_thesis_review.py`
- `thesis-draft-review.pdf`: 28 pages, SHA-256 `ffdee07ad562b579b6faa2d4141096420970c598daa05f6237b74e33df9c40fb`. It contains two review covers, unsigned declaration template, TOC, abbreviation/table/figure lists, introduction, body, references and embedded Figure 3.1.
- `thesis-extract-review.pdf`: 4 pages total (3 content pages), SHA-256 `2a7560f3b144c808433dd843563946c97efe5b17a2d8e8b67b84710b0078dce9`.
- Default-output verification: the exporter default now targets `final-delivery-colab-20261221/` and chooses `thesis-extract-review.pdf` when `THESIS_REVIEW_SRC` is the extract. Both commands ran with `THESIS_REVIEW_OUT` removed; Apple PDFKit confirms 28 and 4 pages and extracts author/supervisor/year metadata.
- Software text reports source ZIP commit `b2ef2bd`: **472 passed, 1 skipped, 19 warnings in 55.46 seconds** and package suite **4/4 in 4.58 seconds**. The sole skip needs the prepared SIMARGL strict-forward artifact excluded from the source ZIP. The focused leakage regression passed **50 tests in 10.42 seconds**. The full local checkout at code commit `be8f26b` with prepared data passed **473/0 skipped/19 warnings in 76.87 seconds**. See [suite receipt](test-suite-final-source-archive-20261221.md), [checkout receipt](test-suite-local-checkout-final-20261221.md), and [leakage receipt](data-leakage-code-audit-20261221.md).
- Scope: review exports only. The author must verify the final date/title template and declaration; supervisors/PTIT must review academic content and required front matter. No signature or academic approval is asserted.
