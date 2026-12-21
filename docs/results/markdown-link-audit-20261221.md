# Markdown local-link inventory audit

- Date: 2026-12-21.
- Scope: every `*.md` below `docs/` in the current checkout.
- Method: scan Markdown link/image destinations, ignore external schemes and fragment-only references, URL-decode local paths, then check each target relative to its source document.
- Scope: **224 Markdown files**.
- Result: **1,447 local target paths checked; 0 missing**. There were 159 external, fragment-only, or empty destinations excluded from filesystem checking.
- Limitation: this checks target existence only. It does not validate that an in-page fragment anchor exists or that an external website is currently reachable.
