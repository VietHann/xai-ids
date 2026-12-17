# Full software suite after sequence-aware packetization checks

- Latest rerun: **336 passed, 4 warnings, 70.56 seconds** on 17 December 2026 (after final package-manifest assertion).
- Command: `docker run --rm -e PYTHONPATH=/work:/work/Framework:/work/.local/tools/scapy-2.8.0 -v "$PWD:/work" -w /work xai-ids:benchmark pytest -q`.
- Runtime: Docker Linux x86_64, Python 3.12.16, CPU.
- Includes 5 packetization tests for pcapng timestamp resolution and filtering, TCP payload segmentation, retransmission-aware sequence-stream fingerprints, and packet-order safeguards. Also covers the package CLI default pointing at the full verified aggregate inventory, plus the multi-label GeNIS conservative CICFlowMeter tuple/window join, E1 15-feature CFM aliases and output column order, frozen CICIDS transfer metrics, derived capture-ID provenance, deterministic bounded TreeSHAP sampling, and GeNIS CSV/SVG summary output alongside the existing repository suite. The new 15-feature mapper and unchanged 7-feature transfer path have dedicated regression coverage.
- An independent scoring replay on the original IoT-23 Capture 8 mapped CSV also matched all five per-seed metrics exactly against its prior transfer receipt.

The software suite verifies code behavior. It does not establish GeNIS capture representativeness, confirmatory external validity, XAI faithfulness, analyst utility, production performance, or an operational SLA.

- Previous full run before manifest publication and final package assertion: **336 passed, 4 warnings, 62.26 seconds**.
