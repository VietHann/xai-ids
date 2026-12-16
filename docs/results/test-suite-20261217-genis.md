# Full software suite after GeNIS transfer addition

- Latest rerun: **323 passed, 4 warnings, 37.01 seconds** on 17 December 2026.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker Linux x86_64, Python 3.12.16, CPU.
- Covers the multi-label GeNIS conservative CICFlowMeter tuple/window join and frozen CICIDS transfer metrics alongside the existing repository suite plus GeNIS CSV/SVG summary output checks.
- An independent scoring replay on the original IoT-23 Capture 8 mapped CSV also matched all five per-seed metrics exactly against its prior transfer receipt.

The software suite verifies code behavior. It does not establish GeNIS capture representativeness, confirmatory external validity, XAI faithfulness, analyst utility, production performance, or an operational SLA.
