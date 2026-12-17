# Full software suite after runtime-bound report receipts

- Result: **353 passed, 1 skipped, 4 warnings, 56.32 seconds** on 17 December 2026.
- Command: `XAI_IMAGE=xai-ids:benchmark XAI_THREADS=2 scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker benchmark image, Python 3.12.16, CPU.
- Includes the complete repository test suite, including six strict CyberFlow cross-extractor join tests, three Stage 1 scorer input-integrity tests, and seven CICIoMT2024 test-PCAP inventory tests (including a symlinked-root rejection regression).
- Targeted checks passed: orchestration and package **11/11** in 1.43 seconds, including runtime-change invalidation; CICIoMT2024 inventory **7/7** in 0.15 seconds; CyberFlow **9/9** in 3.05 seconds.

The skipped test and four warnings are reported as pytest emitted them. This software suite does not validate dataset labels, capture independence, model transfer utility, XAI faithfulness, SOC usefulness, or production performance.
