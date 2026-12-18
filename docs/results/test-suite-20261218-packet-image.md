# Full software suite with packet dependencies

- Result: **360 passed, 0 skipped, 4 warnings, 109.07 seconds**.
- Commit under test: `7ee2267` (`Add packet-enabled research test image`).
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker context `kiri`, `xai-ids:packet`, Python 3.12.16, CPU, 2 vCPU and 7 GiB memory limit.
- Image config digest: `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`.
- The packet image inherits Core and installs pinned Scapy 2.8.0 from `requirements-e6-packet.txt`; image build ran `pip check` successfully.
- Compared with the Core-only run, all five packetization tests previously skipped because Scapy was missing were collected and passed.
- The four warnings are the existing SciPy deprecation, TabNet best-weights notice, and two CPU-device notices.

This suite checks software behavior. It does not establish capture independence,
label validity, transfer performance, or operational XAI faithfulness.
