# Local runtime and Colab recheck

- Checked: 2026-12-21 12:51 Asia/Ho_Chi_Minh.
- Host: macOS 26.7.3, Darwin 25.6.0, MacBookPro16,2 x86_64; Intel Core i5-1038NG7, 4 physical cores / 8 threads, 16 GiB RAM, Intel Iris Plus Graphics with Metal 3 and no CUDA device.
- Storage: data volume 466 GiB total, 63 GiB available; `.local/data` uses 41 GiB and `.local/runs` uses 17 GiB.
- Docker: context `kiri`, Linux x86_64, 2 CPUs and 8,414,224,384 bytes reported memory; the project runner limits jobs to 2 CPUs and 7 GiB. Existing research images include `core`, `benchmark`, `packet`, `cfm-e6`, `cicids-day`, and `cicids-day-e1-pinned`. The packet image ID is `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`.
- Colab CLI read-only usage: authenticated, 245.35 CU remaining, 0.00 CU/hour reported usage, 0 active assignments. No session was created.
- Commands: `sw_vers`; `sysctl -n machdep.cpu.brand_string machdep.cpu.core_count machdep.cpu.thread_count hw.memsize`; `system_profiler SPDisplaysDataType`; `docker info`; `docker image ls`; `df -h .`; `du -sh .local/data .local/runs`; `colab usage`.
- Decision: keep training/reproduction on the existing CPU Docker setup unless a separately justified GPU workload appears. Current E1–E6 and transfer runs already have receipts; the remaining independent-holdout and review gaps are evidence/access constraints, not compute constraints.
- Limit: storage values are a point-in-time snapshot; dataset and run directories were measured but not modified.
