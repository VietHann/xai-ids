# CIC-ToN-IoT transfer preflight: historical decision (superseded for v4)

> This records the 16 December decision made against the legacy UQ inventory available at that time. The hash-verified archive is the UQ CICFlowMeter-v4 artifact and its 5,351,760-row inventory matches the current UQ Cyber Research Centre page. A five-seed supplementary Stage 1 transfer was completed on 17 December; see [the versioned v4 report](../cic-ton-transfer-full.md) and [JSON receipt](cic-ton-transfer-uq-v4-20261217.json). The transfer remains outside the E1 denominator. The receipt below is retained unchanged as a historical preflight record.

**Decision date: 16 December 2026.** CIC-ToN-IoT was evaluated as a possible supplementary external transfer check, outside the E1 denominator. It was excluded before producing any valid target metrics because the verified archive contents materially disagree with the University of Queensland's published inventory.

## Source integrity and observed inventory

The UQ Research Data Manager API identified the open dataset UUID `127784c0-ef9d-11ed-a964-b70596e96ad5`. The downloaded BagIt ZIP was 565,356,342 bytes with SHA-256 `d3f6b20242d1dbcedeb740f357bf4b231391548f45eb74872b4d261acaaf7245`. Its CIC-ToN-IoT CSV was 2,989,504,284 bytes; the ZIP CRC-32, BagIt SHA-1, and a full computed CSV SHA-256 all verified. This makes a partial/corrupt download unlikely, but does not explain the inventory discrepancy.

UQ's [dataset page](https://staff.itee.uq.edu.au/marius/NIDS_datasets/) reports 1,846,373 flows: 1,384,439 benign and 461,934 attacks. A full inventory-only scan of the hash-verified CSV found **5,351,760 flows**: 2,515,236 benign and 2,836,524 attacks. All ten expected label names appeared, the numeric `Label` agreed with `Attack`, and the seven pre-registered common features were finite. The per-class counts also differed materially; for example, UQ lists 25,306 XSS rows while this artifact contains 2,149,308.

The exact hashes and both inventories are in [the machine-readable receipt](cic-ton-transfer-preflight-20261216.json). The scan ran on a dedicated Colab T4 session and did not call or score a model. The dedicated session was stopped after the scan.

## Decision and limits

No CIC-ToN-IoT transfer result is reported. A preceding execution was interrupted after streaming model predictions beyond the row count already inconsistent with UQ's published inventory. It wrote no result artifact; those partial predictions and the source-only fits are discarded and must not be interpreted as measurements. The audit does not determine whether the UQ page is stale, the deposited ZIP is a different revision, or the file contains duplicated/expanded flows. Reconciliation with the dataset authors or a separately versioned artifact would be needed before a valid transfer run.

This preflight does not change the study denominator: SIMARGL2021 public v1 `LABEL` remains the primary source; SIMARGL2022 v1 `ALERT` remains separately reported. The UQ dataset is not counted as an E1 run or as a completed transfer test.
