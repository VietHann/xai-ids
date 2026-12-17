# Full software suite after capture-day E1 matrix support

- Latest rerun: **340 passed, 4 warnings, 72.28 seconds** on 17 December 2026 (after per-seed subset-resume coverage for the capture-day E1 matrix).
- Command: `docker run --rm -e PYTHONPATH=/work:/work/Framework:/work/.local/tools/scapy-2.8.0 -v "$PWD:/work" -w /work xai-ids:benchmark pytest -q`.
- Runtime: Docker Linux x86_64, Python 3.12.16, CPU.
- Includes 9 CICIDS capture-day audit tests, including DNN two-class probability validation for four disjoint day folds, all seven E1 models, seed-level checkpoint/resume provenance, and mean/sample-SD aggregation; 5 packetization tests for pcapng timestamp resolution and filtering, TCP payload segmentation, retransmission-aware sequence-stream fingerprints, and packet-order safeguards; plus the package CLI, GeNIS join, E1 15-feature mapper, frozen transfer, TreeSHAP sampling, and report generation regressions.
- An independent scoring replay on the original IoT-23 Capture 8 mapped CSV also matched all five per-seed metrics exactly against its prior transfer receipt.

The software suite verifies code behavior. It does not establish GeNIS capture representativeness, confirmatory external validity, XAI faithfulness, analyst utility, production performance, or an operational SLA.

- Previous full run after capture-day E1 matrix support but before DNN inference adapter coverage: **338 passed, 4 warnings, 43.71 seconds**. The next full run before per-seed subset-resume coverage had **340 passed, 4 warnings, 52.66 seconds**; an earlier run had 336 passed, 4 warnings, 70.56 seconds.
