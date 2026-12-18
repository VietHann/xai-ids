# Full packet-enabled suite after SIMARGL split binding

- Result: **362 passed, 0 skipped, 4 warnings, 86.42 seconds**.
- Commit under test: `5fc489a` (`Bind SIMARGL E6 reports to grouped E1 split`).
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker context `kiri`, `xai-ids:packet`, Python 3.12.16, CPU, 2 vCPU and 7 GiB memory limit; Scapy 2.8.0 installed.
- The four warnings are the existing SciPy deprecation, TabNet best-weights notice, and two CPU-device notices.
- New regression coverage verifies that the current grouped-vector E6 SIMARGL receipt is accepted and the superseded split is rejected by manifest hash.

The report generator was also run against the published E1–E6 receipts. It
verified 105 E1 runs and exported 21 CSV, 11 PNG, and 1 SVG. Stage 1 E6
includes NSL, CICIDS, and the canonical SIMARGL grouped-vector receipt. The
SIMARGL E1 manifest is
`11dc427dde3d32dcb334f34bc9d7d746d28e0da8cafa9358c998f80b731824a1`; the
older receipt with manifest `fb9f45a05c70aad179ed09960cf796adcc348a9d9acc8bdf1a089590a0f90ec1`
is rejected. Current SIMARGL grouped-vector LIME MAE is 0.6402 ± 0.0262,
against the constant-at-anchor baseline 0.07523 ± 0.00321.

This suite checks software behavior. It does not establish capture independence,
label validity, transfer performance, or operational XAI faithfulness.
