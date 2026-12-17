# Full software suite after GeNIS provenance and shift diagnostics

- Latest rerun: **328 passed, 4 warnings, 54.09 seconds** on 17 December 2026.
- Command: `docker run --rm -v "$PWD:/work" -w /work xai-ids:benchmark python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker Linux x86_64, Python 3.12.16, CPU.
- Covers the multi-label GeNIS conservative CICFlowMeter tuple/window join, frozen CICIDS transfer metrics, derived capture-ID provenance, deterministic bounded TreeSHAP sampling, and GeNIS CSV/SVG summary output alongside the existing repository suite.
- An independent scoring replay on the original IoT-23 Capture 8 mapped CSV also matched all five per-seed metrics exactly against its prior transfer receipt.

The software suite verifies code behavior. It does not establish GeNIS capture representativeness, confirmatory external validity, XAI faithfulness, analyst utility, production performance, or an operational SLA.
