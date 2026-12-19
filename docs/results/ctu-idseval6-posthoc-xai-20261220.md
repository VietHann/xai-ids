# CTU-IDSEVAL-6 post-hoc TreeSHAP diagnostic

**Status:** supplementary exploratory analysis; outside E1/E6 acceptance denominators.

Explained 13,026 hash-bound joined rows across five frozen CICIDS E1 seeds (65,130 row-seed explanations). Maximum raw-margin additivity error: 5.33e-14 (tolerance 1e-8).

Mean absolute contributions are averaged within each capture, publisher label, frozen threshold outcome and seed. Values are in raw model-margin units.

| Capture | Label | Outcome | Seed | Rows | Top 5 features by frequency |
|---|---|---|---:|---:|---|
| ctu-idseval-6-benign-user-traffic-1 | Normal | false_positive | 42 | 3 | Total Length of Bwd Packets (3), Destination Port (3), Init_Win_bytes_backward (3), Bwd Packet Length Mean (2), Init_Win_bytes_forward (2) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | true_negative | 42 | 742 | Bwd Packet Length Mean (716), Init_Win_bytes_backward (684), Destination Port (629), Total Length of Bwd Packets (498), Bwd Packet Length Max (481) |
| ctu-idseval-6-malicious-malware-1 | Attack | false_negative | 42 | 3699 | Destination Port (3697), Bwd Packet Length Mean (3690), Init_Win_bytes_forward (3675), Average Packet Size (3644), Packet Length Mean (3639) |
| ctu-idseval-6-malicious-malware-1 | Attack | true_positive | 42 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Bwd Packet Length Mean (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-malware-1 | Normal | true_negative | 42 | 11 | Total Length of Bwd Packets (11), Destination Port (11), Bwd Packet Length Mean (11), Init_Win_bytes_backward (11), Init_Win_bytes_forward (9) |
| ctu-idseval-6-malicious-malware-2 | Attack | false_negative | 42 | 6269 | Destination Port (6269), Total Length of Bwd Packets (6249), Init_Win_bytes_backward (6122), Average Packet Size (5974), Packet Length Mean (5973) |
| ctu-idseval-6-malicious-malware-2 | Attack | true_positive | 42 | 2204 | Total Length of Bwd Packets (2204), Destination Port (2204), Init_Win_bytes_backward (2204), Packet Length Std (2203), Packet Length Mean (2203) |
| ctu-idseval-6-malicious-malware-2 | Normal | false_positive | 42 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-malware-2 | Normal | true_negative | 42 | 5 | Destination Port (5), Bwd Packet Length Mean (5), Init_Win_bytes_backward (5), Init_Win_bytes_forward (5), Total Length of Fwd Packets (4) |
| ctu-idseval-6-malicious-portscan-1 | Attack | false_negative | 42 | 3 | Destination Port (3), Init_Win_bytes_backward (3), Init_Win_bytes_forward (3), Average Packet Size (3), Packet Length Mean (2) |
| ctu-idseval-6-malicious-portscan-1 | Attack | true_positive | 42 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Average Packet Size (2), Packet Length Mean (2), Bwd Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-2 | Attack | false_negative | 42 | 1 | Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Average Packet Size (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-2 | Attack | true_positive | 42 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Average Packet Size (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-3 | Attack | false_negative | 42 | 82 | Destination Port (82), Init_Win_bytes_backward (82), Init_Win_bytes_forward (82), Average Packet Size (82), Packet Length Mean (81) |
| ctu-idseval-6-malicious-portscan-3 | Attack | true_positive | 42 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Average Packet Size (2), Packet Length Mean (2), Bwd Packet Length Mean (1) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | false_positive | 43 | 4 | Total Length of Bwd Packets (4), Destination Port (4), Init_Win_bytes_backward (4), Init_Win_bytes_forward (3), Bwd Packet Length Mean (2) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | true_negative | 43 | 741 | Init_Win_bytes_backward (700), Bwd Packet Length Mean (673), Destination Port (585), Packet Length Std (517), Total Length of Bwd Packets (471) |
| ctu-idseval-6-malicious-malware-1 | Attack | false_negative | 43 | 3699 | Destination Port (3696), Bwd Packet Length Mean (3694), Init_Win_bytes_backward (3693), Init_Win_bytes_forward (3674), Packet Length Mean (3639) |
| ctu-idseval-6-malicious-malware-1 | Attack | true_positive | 43 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Bwd Packet Length Mean (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-malware-1 | Normal | true_negative | 43 | 11 | Total Length of Bwd Packets (11), Bwd Packet Length Mean (11), Init_Win_bytes_backward (11), Packet Length Std (8), Init_Win_bytes_forward (8) |
| ctu-idseval-6-malicious-malware-2 | Attack | false_negative | 43 | 8472 | Bwd Packet Length Mean (8471), Total Length of Bwd Packets (8432), Destination Port (8325), Init_Win_bytes_backward (8325), Packet Length Mean (8176) |
| ctu-idseval-6-malicious-malware-2 | Attack | true_positive | 43 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Bwd Packet Length Mean (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-malware-2 | Normal | false_positive | 43 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-malware-2 | Normal | true_negative | 43 | 5 | Bwd Packet Length Mean (5), Init_Win_bytes_backward (5), Init_Win_bytes_forward (5), Destination Port (4), Total Length of Fwd Packets (4) |
| ctu-idseval-6-malicious-portscan-1 | Attack | false_negative | 43 | 1 | Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Average Packet Size (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-1 | Attack | true_positive | 43 | 4 | Destination Port (4), Init_Win_bytes_backward (4), Init_Win_bytes_forward (4), Packet Length Mean (4), Total Length of Bwd Packets (2) |
| ctu-idseval-6-malicious-portscan-2 | Attack | true_positive | 43 | 2 | Destination Port (2), Init_Win_bytes_backward (2), Init_Win_bytes_forward (2), Packet Length Mean (2), Total Length of Bwd Packets (1) |
| ctu-idseval-6-malicious-portscan-3 | Attack | false_negative | 43 | 1 | Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Average Packet Size (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-3 | Attack | true_positive | 43 | 83 | Destination Port (83), Init_Win_bytes_backward (83), Init_Win_bytes_forward (83), Packet Length Mean (83), Bwd Packet Length Mean (81) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | false_positive | 44 | 4 | Total Length of Bwd Packets (4), Destination Port (4), Init_Win_bytes_backward (4), Bwd Packet Length Mean (3), Init_Win_bytes_forward (3) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | true_negative | 44 | 741 | Bwd Packet Length Mean (697), Destination Port (690), Init_Win_bytes_backward (690), Bwd Packet Length Max (631), Total Length of Bwd Packets (510) |
| ctu-idseval-6-malicious-malware-1 | Attack | false_negative | 44 | 3679 | Destination Port (3678), Init_Win_bytes_backward (3675), Bwd Packet Length Mean (3669), Init_Win_bytes_forward (3653), Packet Length Mean (3639) |
| ctu-idseval-6-malicious-malware-1 | Attack | true_positive | 44 | 21 | Total Length of Bwd Packets (21), Destination Port (21), Bwd Packet Length Mean (21), Init_Win_bytes_backward (21), Init_Win_bytes_forward (21) |
| ctu-idseval-6-malicious-malware-1 | Normal | true_negative | 44 | 11 | Total Length of Bwd Packets (11), Bwd Packet Length Mean (11), Init_Win_bytes_backward (11), Total Length of Fwd Packets (11), Init_Win_bytes_forward (8) |
| ctu-idseval-6-malicious-malware-2 | Attack | false_negative | 44 | 6269 | Destination Port (6269), Bwd Packet Length Mean (6268), Total Length of Bwd Packets (6160), Init_Win_bytes_backward (6125), Packet Length Std (6078) |
| ctu-idseval-6-malicious-malware-2 | Attack | true_positive | 44 | 2204 | Total Length of Bwd Packets (2204), Destination Port (2204), Bwd Packet Length Mean (2204), Init_Win_bytes_backward (2204), Total Length of Fwd Packets (2203) |
| ctu-idseval-6-malicious-malware-2 | Normal | false_positive | 44 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-malware-2 | Normal | true_negative | 44 | 5 | Bwd Packet Length Mean (5), Init_Win_bytes_backward (5), Total Length of Fwd Packets (5), Init_Win_bytes_forward (5), Destination Port (4) |
| ctu-idseval-6-malicious-portscan-1 | Attack | false_negative | 44 | 3 | Total Length of Bwd Packets (3), Destination Port (3), Init_Win_bytes_backward (3), Init_Win_bytes_forward (3), Packet Length Std (2) |
| ctu-idseval-6-malicious-portscan-1 | Attack | true_positive | 44 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Init_Win_bytes_backward (2), Init_Win_bytes_forward (2), Packet Length Mean (2) |
| ctu-idseval-6-malicious-portscan-2 | Attack | false_negative | 44 | 1 | Packet Length Std (1), Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-portscan-2 | Attack | true_positive | 44 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-3 | Attack | false_negative | 44 | 82 | Total Length of Bwd Packets (82), Destination Port (82), Init_Win_bytes_backward (82), Init_Win_bytes_forward (82), Packet Length Std (81) |
| ctu-idseval-6-malicious-portscan-3 | Attack | true_positive | 44 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Init_Win_bytes_backward (2), Init_Win_bytes_forward (2), Packet Length Mean (2) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | false_positive | 45 | 4 | Total Length of Bwd Packets (4), Destination Port (4), Init_Win_bytes_backward (4), Bwd Packet Length Mean (3), Init_Win_bytes_forward (3) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | true_negative | 45 | 741 | Bwd Packet Length Mean (719), Init_Win_bytes_backward (701), Bwd Packet Length Max (656), Destination Port (593), Total Length of Bwd Packets (588) |
| ctu-idseval-6-malicious-malware-1 | Attack | false_negative | 45 | 3699 | Destination Port (3697), Bwd Packet Length Mean (3687), Init_Win_bytes_forward (3679), Total Length of Fwd Packets (3649), Packet Length Mean (3639) |
| ctu-idseval-6-malicious-malware-1 | Attack | true_positive | 45 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Bwd Packet Length Mean (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-malware-1 | Normal | true_negative | 45 | 11 | Total Length of Bwd Packets (11), Destination Port (11), Bwd Packet Length Mean (11), Init_Win_bytes_backward (11), Init_Win_bytes_forward (9) |
| ctu-idseval-6-malicious-malware-2 | Attack | false_negative | 45 | 6269 | Total Length of Fwd Packets (6269), Total Length of Bwd Packets (6160), Init_Win_bytes_backward (6124), Destination Port (6122), Packet Length Mean (5973) |
| ctu-idseval-6-malicious-malware-2 | Attack | true_positive | 45 | 2204 | Total Length of Bwd Packets (2204), Destination Port (2204), Total Length of Fwd Packets (2203), Average Packet Size (2203), Packet Length Mean (2203) |
| ctu-idseval-6-malicious-malware-2 | Normal | false_positive | 45 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Total Length of Fwd Packets (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-malware-2 | Normal | true_negative | 45 | 5 | Destination Port (5), Bwd Packet Length Mean (5), Init_Win_bytes_forward (5), Bwd Packet Length Max (4), Total Length of Fwd Packets (4) |
| ctu-idseval-6-malicious-portscan-1 | Attack | false_negative | 45 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-1 | Attack | true_positive | 45 | 4 | Total Length of Bwd Packets (4), Destination Port (4), Init_Win_bytes_backward (4), Init_Win_bytes_forward (4), Packet Length Mean (4) |
| ctu-idseval-6-malicious-portscan-2 | Attack | true_positive | 45 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Init_Win_bytes_backward (2), Init_Win_bytes_forward (2), Packet Length Mean (2) |
| ctu-idseval-6-malicious-portscan-3 | Attack | false_negative | 45 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-3 | Attack | true_positive | 45 | 83 | Total Length of Bwd Packets (83), Destination Port (83), Init_Win_bytes_backward (83), Init_Win_bytes_forward (83), Packet Length Mean (83) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | false_positive | 46 | 4 | Total Length of Bwd Packets (4), Destination Port (4), Init_Win_bytes_backward (4), Init_Win_bytes_forward (3), Bwd Packet Length Mean (2) |
| ctu-idseval-6-benign-user-traffic-1 | Normal | true_negative | 46 | 741 | Init_Win_bytes_backward (714), Destination Port (708), Bwd Packet Length Mean (666), Bwd Packet Length Max (535), Total Length of Bwd Packets (523) |
| ctu-idseval-6-malicious-malware-1 | Attack | false_negative | 46 | 3699 | Destination Port (3699), Init_Win_bytes_backward (3693), Bwd Packet Length Mean (3686), Init_Win_bytes_forward (3659), Packet Length Mean (3638) |
| ctu-idseval-6-malicious-malware-1 | Attack | true_positive | 46 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Bwd Packet Length Mean (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1) |
| ctu-idseval-6-malicious-malware-1 | Normal | true_negative | 46 | 11 | Bwd Packet Length Mean (11), Init_Win_bytes_backward (11), Total Length of Fwd Packets (11), Total Length of Bwd Packets (10), Destination Port (9) |
| ctu-idseval-6-malicious-malware-2 | Attack | false_negative | 46 | 6269 | Destination Port (6269), Total Length of Bwd Packets (6161), Init_Win_bytes_backward (5975), Average Packet Size (5974), Packet Length Mean (5973) |
| ctu-idseval-6-malicious-malware-2 | Attack | true_positive | 46 | 2204 | Total Length of Bwd Packets (2204), Destination Port (2204), Init_Win_bytes_backward (2204), Average Packet Size (2203), Packet Length Mean (2203) |
| ctu-idseval-6-malicious-malware-2 | Normal | false_positive | 46 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-malware-2 | Normal | true_negative | 46 | 5 | Destination Port (5), Bwd Packet Length Mean (5), Total Length of Fwd Packets (5), Init_Win_bytes_forward (4), Init_Win_bytes_backward (3) |
| ctu-idseval-6-malicious-portscan-1 | Attack | false_negative | 46 | 3 | Destination Port (3), Init_Win_bytes_backward (3), Init_Win_bytes_forward (3), Average Packet Size (3), Packet Length Mean (2) |
| ctu-idseval-6-malicious-portscan-1 | Attack | true_positive | 46 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Init_Win_bytes_backward (2), Average Packet Size (2), Packet Length Mean (2) |
| ctu-idseval-6-malicious-portscan-2 | Attack | false_negative | 46 | 1 | Destination Port (1), Init_Win_bytes_backward (1), Init_Win_bytes_forward (1), Average Packet Size (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-2 | Attack | true_positive | 46 | 1 | Total Length of Bwd Packets (1), Destination Port (1), Init_Win_bytes_backward (1), Average Packet Size (1), Packet Length Mean (1) |
| ctu-idseval-6-malicious-portscan-3 | Attack | false_negative | 46 | 82 | Destination Port (82), Init_Win_bytes_backward (82), Init_Win_bytes_forward (82), Average Packet Size (82), Packet Length Mean (81) |
| ctu-idseval-6-malicious-portscan-3 | Attack | true_positive | 46 | 2 | Total Length of Bwd Packets (2), Destination Port (2), Init_Win_bytes_backward (2), Average Packet Size (2), Packet Length Mean (2) |

## Limits

TreeSHAP additivity verifies decomposition of each frozen model output. It does not establish causal effects, faithfulness to the underlying network event, label correctness, SOC utility, or operational alert quality. The joined subset has low capture-dependent coverage, publisher labels are not independently adjudicated, and source extractor provenance is unbound. Interpret small cohorts descriptively.
