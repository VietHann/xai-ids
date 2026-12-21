# CIC-DDoS2019 transfer file access recheck (21/12/2026)

## Scope and protocol status

After freezing the [Stage 1 transfer protocol](../cic-ddos2019-transfer-protocol.md),
check whether the Mendeley Data V1 aggregate CSV can be obtained through its
public file URL. This is an access-only recheck. No target file bytes, rows, or
labels were obtained or read; no source bundle was loaded and no model was
scored.

## Publisher metadata and outcome

The [Mendeley V1 record](https://data.mendeley.com/datasets/ssnc74xm6r/1) public
file inventory lists `cicddos2019_dataset.csv`, size 154,662,153 bytes, with
SHA-256 `97af3b16e45f5309a6492cc16d947a74fdc135267f03756b8cea2eb13f4b2379`.
It is listed under CC BY 4.0. A direct unauthenticated request to its public
file URL returned HTTP 403 with a Cloudflare challenge before any bytes were
received. The challenge was not bypassed.

The access gate therefore did not pass. This receipt does not establish the
file's actual hash or schema, presence of both labels, feature compatibility,
or any transfer performance. Keep CIC-DDoS2019 outside the E1 denominator and
report no transfer score. A future ordinary public download may restart only
at the protocol's pinned size/hash gate.

## Receipt

- Checked: `2026-12-21T08:37:18Z`.
- Dataset record: DOI `10.17632/ssnc74xm6r.1`, version 1.
- File-body response: HTTP 403, Cloudflare challenge; bytes received: 0.
- Rows/labels read: no. Model loaded/scored: no. E1 denominator changed: no.
- Raw data is not included in the repository or delivery package.
