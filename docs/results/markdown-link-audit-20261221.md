# Markdown local-link inventory audit

- Date: 2026-12-21.
- Scope: every `*.md` below `docs/`.
- Method: scan all `*.md` files below `docs/` for inline Markdown links and images, ignore external schemes and fragment-only references, URL-decode each local path, and check that it exists relative to the source document.
- Scope: **219 Markdown files**.
- Result: **1,422 local target paths checked; 0 missing**. There were 152 external, fragment-only, or empty destinations excluded from filesystem checking.
- Limitation: this checks target existence only. It does not validate that an in-page fragment anchor exists or that an external website is currently reachable.
