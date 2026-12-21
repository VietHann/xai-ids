# Final local runtime recheck

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Host: macOS 26.7.3, build 25G342; Intel Core i5-1038NG7, 4 physical/8 logical cores; 16 GiB RAM; Intel Iris Plus Graphics, Metal 3, no NVIDIA/CUDA device.
- Disk: 58 GiB free on the 466 GiB volume at the time of check.
- Host Python: 3.9.6. Research container: Python 3.12.16, Linux amd64; Docker image `xai-ids:packet`, digest `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`.
- Docker server: 2 CPUs, 8,414,224,384 bytes available; `scripts/local.sh` job limits remain 2 CPUs/7 GiB.
- PyTorch: `2.14.1+cpu`; `torch.cuda.is_available() == False`; `torch.version.cuda is None`.
- Commands: `sw_vers`; `sysctl -n machdep.cpu.brand_string hw.physicalcpu hw.logicalcpu`; `sysctl -n hw.memsize`; `df -h /`; `python3 --version`; `docker version`; `docker image inspect xai-ids:packet`; `scripts/local.sh run python -c ...`; `docker info`.
- This verifies current machine/container settings, not model performance or available Colab quota.
