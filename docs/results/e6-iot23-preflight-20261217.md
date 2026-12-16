# IoT-23 PCAP source preflight (17/12/2026)

## Decision

IoT-23 v1 is a viable *candidate source* for a separately scoped PCAP/XAI
experiment. It does not extend the E1 denominator and it is not E6 evidence yet:
the current attempt only verifies the paired source files and their label log.
The repository's CICIDS model expects CICFlowMeter features, while the supplied
labels are attached to Zeek connections; a separate extraction and model
protocol would be required. Do not combine this source with SIMARGL2021 or
describe it as validation of the existing checkpoint.

## Source and local inventory

The official [IoT-23 dataset page](https://www.stratosphereips.org/datasets-iot23)
states that v1 provides original PCAPs and per-capture `conn.log.labeled` files;
it describes manual analyst labeling and Flaber rules. The selected
`CTU-IoT-Malware-Capture-34-1` capture is listed with 1,923 Benign, 6,706 C&C,
14,394 DDoS, and 122 horizontal port scan connections. The publisher FAQ says
permission is not required when the source is cited; Zenodo identifies the
release as CC BY 4.0. Cite Garcia, Parmisano, and Erquiaga (2020),
<https://doi.org/10.5281/zenodo.4743746>.

Downloaded only the paired PCAP and Zeek label log to the ignored `.local/data`
directory; no archive or malware binary was downloaded:

| File | Bytes | SHA-256 |
|---|---:|---|
| `capture.pcap` | 126,317,980 | `92ec7e2f6658ee4b007d0b816986c46cc0338bc5e2bec6ceaaca566c695e4699` |
| `conn.log.labeled` | 2,926,718 | `d69e49b2aae8c1bd33286936531658202dec47d989f0439bad3f8be180467a6e` |

The downloaded log has 23,145 well-formed records and 23,145 unique connection
UIDs. Its binary `label` counts are 1,923 Benign and 21,222 Malicious; detailed
labels are 6,706 C&C, 14,394 DDoS, 122 PartOfAHorizontalPortScan, and 1,923
unset (`-`) for benign rows. These counts match the official scenario table.

## Extraction check and limits

An attempt to re-extract the original PCAP with the repository's pinned
CICFlowMeter 4.0 package stopped at native initialization:
`UnsatisfiedLinkError: com.slytechs.library.NativeLibrary.dlopen`. It failed
under both the available Java 21 and Java 8 containers, before producing any
flow rows. Therefore no independent PCAP-to-label join, feature parity, model
score, or explanation was measured. The presence of publisher-supplied
Zeek-labelled rows is useful provenance, but it cannot substitute for a
reproduced extraction when evaluating packet-level changes.

The next valid experiment would pin a compatible Zeek/CICFlowMeter environment,
reproduce a per-flow mapping against the publisher log, and define a separate
capture-held-out training/evaluation protocol. Until those checks pass, this
preflight is context for future work only; it does not close the E6 structural
perturbation gap.
