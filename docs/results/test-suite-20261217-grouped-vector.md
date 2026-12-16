# Full software suite after grouped SIMARGL preparation

- Result: **316 passed, 6 warnings, 34.14 seconds**.
- Scope: full repository test suite after adding checksum-verified
  SIMARGL2021 grouped-vector preparation and Colab E1 packaging/runner support.
- The three new preparation tests cover deterministic grouping, keeping
  conflicting labels together without feature-vector overlap, and invalid input.
- The six warnings are four existing SciPy/PyTorch TabNet notices and two
  read-only pytest cache notices from the Docker environment.

This receipt verifies software behavior only. It does not validate scientific
performance, capture independence, sensor `ALERT` semantics, or XAI faithfulness.
