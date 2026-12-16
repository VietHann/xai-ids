# Full software suite after grouped SIMARGL preparation

- Latest rerun: **316 passed, 4 warnings, 31.75 seconds** on 17 December 2026.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker context `kiri`, Linux x86_64, Python 3.12.16, CPU.
- Scope: full repository test suite after adding checksum-verified
  SIMARGL2021 grouped-vector preparation and Colab E1 packaging/runner support.
- The three new preparation tests cover deterministic grouping, keeping
  conflicting labels together without feature-vector overlap, and invalid input.
- The four warnings are existing SciPy/PyTorch TabNet notices. Disabling
  pytest’s cache provider prevents the prior read-only cache notices.

This receipt verifies software behavior only. It does not validate scientific
performance, capture independence, sensor `ALERT` semantics, or XAI faithfulness.
