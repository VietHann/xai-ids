# E6 CICIDS packet capture reproduction pilot

**Status: full capture parsed; only an exploratory partial label join succeeded.**
This is a data-provenance audit, not a new model result or E6 faithfulness
metric. It tests the pinned CICFlowMeter against the CICIDS-2017 Tuesday
publisher CSV before attempting packet-level XAI perturbations.

## Inputs and environment

- Publisher data came from the pinned
  [`bencorn/CICIDS2017` snapshot](https://huggingface.co/datasets/bencorn/CICIDS2017/tree/811c007f08d693a8a8b4226c197c138391806ce6/csvs),
  commit `811c007f08d693a8a8b4226c197c138391806ce6`. The Tuesday CSV is
  135,078,995 bytes, SHA-256
  `52b8692ae8c7d2ed04671fe2b98335693c0a92c7ab157d8c8b534d6523080851`.
- The paired PCAP from `pcaps/` in the same snapshot is 11,048,283,608 bytes,
  SHA-256 `080c2250154c5a174c03660ed0f75a3858d41a27511ba716e780d7bcb1ec4c57`.
  `tcpdump` read it as PCAP-NG. The full file remains in ignored `.local/`.
- CICFlowMeter was built from
  [`ahlashkari/CICFlowMeter`](https://github.com/ahlashkari/CICFlowMeter/tree/98a5ebad0df579cc8b43eedd3421b3ae87699901)
  commit `98a5ebad0df579cc8b43eedd3421b3ae87699901` on a temporary standard
  Colab CPU runtime (Java 21, Maven 3.8.7). Build used the source repository's
  bundled jnetpcap 1.4.1 JAR and Linux native library. Its CLI uses a
  120-second flow timeout, 5-second activity timeout, IPv4 enabled, and IPv6
  disabled.
- The observed mismatch is consistent with published CICIDS2017 provenance
  findings, not evidence that a wider join tolerance is appropriate. Rosay et
  al. report that the publisher's original `*_ISCX.csv` files came from an
  earlier CICFlowMeter version unavailable in the released source, so those
  files cannot be exactly regenerated from the supplied PCAP with the public
  tool. Their comparison also found differences in feature calculations,
  protocol detection, TCP flow termination, and labeling ([paper, §3.1–3.2](https://www.scitepress.org/PublishedPapers/2022/107740/107740.pdf#page=3)).
  The CICFlowMeter fork used for the authors' improved release changes TCP
  termination behavior and is paired with regenerated data/labels ([authors'
  tool and dataset notes](https://intrusion-detection.distrinet-research.be/WTMC2021/tools_datasets.html)).
  Re-extracting with that fork would define a new flow/label protocol; it would
  not recreate the original `*_ISCX.csv` rows or validate this exploratory join.
- The first 50,000 packets were used as a pilot to select a 38-feature
  comparison signature from 77 shared numeric fields. The 38 fields met at
  least 99.5% agreement among the 2,152 pilot flows with a unique six-field
  core key; 2,145/2,152 matched all 38. This signature was fixed before
  applying it to the full capture, but it was selected after inspecting the
  pilot and was not preregistered. The resulting join remains exploratory.
  Pilot packet and flow files remain under ignored `.local/`.

## Full-capture extraction and join

CICFlowMeter processed 11,551,954 packets: 11,503,512 accepted and 48,442
discarded. It emitted 386,846 flows (386,847 CSV lines including the header).
The extracted CSV is 207,034,166 bytes, SHA-256
`2d5395b3d606713f467cb31bbd442a80a461028feb709f00d28cba899f198142`. The
full CSV is also kept under ignored `.local/`; neither the PCAP nor the flow
file is in Git.

The publisher CSV has 445,909 rows: 432,074 BENIGN, 7,938 FTP-Patator, and
5,897 SSH-Patator. The exploratory join first indexed six rounded core fields
(destination port, duration, forward/backward packet counts and byte totals),
then required all 38 pilot-signature features to match within relative
tolerance `1e-6` and absolute tolerance `1e-5`.

| Join outcome | Flow rows |
|---|---:|
| Extracted flows | 386,846 |
| A candidate on the six-field key | 273,925 |
| No six-field key candidate | 112,921 |
| Unique 38-field signature match | 219,809 |
| Ambiguous signature match | 50,128 |
| Key candidate without a signature match | 3,988 |

The 219,809 unique signature matches inherit 212,607 BENIGN, 4,218
FTP-Patator, and 2,984 SSH-Patator labels from the publisher CSV. However, 150
publisher rows were reused by 1,409 flow mappings, so these are not a clean
one-to-one flow correspondence. No row-level publisher identifier or packet
tuple exists in its ML CSV to independently resolve those collisions.

Most importantly, **zero** uniquely joined rows matched all 77 shared numeric
features. Mean feature agreement on the unique signature joins was 85.3619%.
The largest differences were Subflow Fwd/Bwd Packets and Bytes, initial TCP
window fields, header lengths, and bulk statistics. This establishes a useful
partial label join for audit, but it does not reproduce the publisher feature
extractor exactly. The first 50,000-packet candidate discrepancy (duration 703
vs. 640; backward packets 7 vs. 4) was therefore not evidence of a corrupt
PCAP or CSV; the full comparison confirms broader extractor differences.

Aggregate machine-readable output is in
[`e6-cicids-pcap-reproduction.json`](e6-cicids-pcap-reproduction.json). The
comparison can be rerun after acquiring the pinned PCAP and CICFlowMeter output:

```sh
python3 scripts/audit_cicids_pcap_reproduction.py \
  .local/data/cicids-2017/Tuesday-WorkingHours.pcap_ISCX.csv \
  .local/data/cicids-2017/pcaps/Tuesday-WorkingHours.pcap_Flow.csv \
  --out .local/runs/cicids-pcap-audit/report.json \
  --pcap-sha256 080c2250154c5a174c03660ed0f75a3858d41a27511ba716e780d7bcb1ec4c57 \
  --extractor-commit 98a5ebad0df579cc8b43eedd3421b3ae87699901
```

## Research implication

This audit does not compute a model or XAI metric and does not change the E1
denominator. It does not establish a packet-to-flow ground-truth mapping,
label-invariant perturbations, or an independent capture/session holdout.
Existing feature-space donor and dependency-block diagnostics must still be
reported as exploratory proxies, not structure-preserving faithfulness.
The original `*_ISCX.csv` extractor cannot be pinned from released source, so
an exact packet-to-publisher-row intervention is not currently reproducible.
If pursuing a new E6 packet experiment, use a paired, documented extractor
and labeler release end to end: regenerate features from PCAP, train a new
model on those regenerated features, then preregister packet operations with
flow-splitting, label-change, and rejection rules. Report it as a new protocol,
not as a reproduction or replacement for the main E1 denominator. A join to
the existing original CSV must exclude ambiguous and reused rows and remain
exploratory. Tuesday contains only BENIGN, FTP-Patator, and SSH-Patator; it
cannot serve as a multi-capture holdout. The temporary CPU runtime was stopped
after extraction and comparison; the unrelated L4 session was left untouched.
