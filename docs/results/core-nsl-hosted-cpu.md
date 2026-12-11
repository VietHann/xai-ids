# NSL-KDD hosted CPU reproduction — seed 42

Run: https://github.com/VietHann/xai-ids/actions/runs/48732412610
Commit: f6f9ccec89323212c528c6b3389b2d43283c146c
Artifact: https://github.com/VietHann/xai-ids/actions/runs/48732412610/artifacts/16494194894
Artifact SHA256: 7c0b5bc9a710e9bfd6cb6b694878206c40dbaa5b8c76040eb343a53553897da5

Fresh CPU training, 12 targeted tests passed. Mirror files: train 125973 rows, SHA256 1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95; test 22544 rows, SHA256 fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84. Original handoff byte identity not yet independently established.

| Metric | Validation | Test |
|---|---:|---:|
| Gate FPR | 0.00994803 | 0.08444033 |
| Gate FNR | 0.00017056 | 0.17618639 |
| Gate ROC AUC | 0.99998501 | 0.96086282 |
| End-to-end macro F1 | 0.89607241 | 0.62367363 |
| End-to-end MCC | 0.98842949 | 0.69852043 |

Threshold 0.004701691526202992, selected on validation only. Test gate TN/FP/FN/TP = 8891/820/2261/10572. Wrong attack type: 1471. Test class F1 Normal 0.85232229, DoS 0.87641036, Probe 0.63701635, R2L 0.40646529, U2R 0.34615385. R2L missed at gate 1765/2885; U2R 19/67.

Mixed demo: 4 rows, 2 alerts, 2 explained. Clear: 2 rows, zero alerts/explanations. JSON/HTML checks passed. Aggregate evaluation read from downloaded artifact. This reproduces the prior seed-42 result, not a new independent test population. Test FPR exceeds validation budget; no test tuning. Full suite, moved bundle and review policy end-to-end remain separate checks.
