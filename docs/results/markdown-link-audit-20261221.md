# Markdown local-link inventory audit

- Date: 2026-12-21.
- Scope: every `*.md` below `docs/`.
- Method: scan Markdown inline-link/image destinations, ignore external schemes and fragment-only references, URL-decode the local path, and verify that the resolved target exists relative to the source document.
- Result: **1,419 local target paths checked; 0 missing**. There were 152 external or fragment-only destinations excluded from filesystem checking.
- Limitation: this checks target existence only. It does not validate that an in-page fragment anchor exists or that an external website is currently reachable.
