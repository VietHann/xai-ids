# IoT-23 Capture 34-1 packetization preflight

This was a score-blind support check for the supplemental E6 packetization
protocol. The official IoT-23 v1 publisher log uses the legacy `det_label`
header. The selector now aliases it to its canonical detailed-label field;
the parser regression is covered by the candidate-selector test.

Under the frozen eligibility rule (TCP, positive Zeek `orig_bytes +
resp_bytes`, duration in `(0,120]` seconds), the log contains 23,145 rows,
including 21,331 TCP rows and 1,645 positive-byte, duration-eligible rows:
**12 Normal and 1,633 Attack**. The hash-ordered pool therefore contains 12
Normal and 100 Attack candidates. It does not meet the minimum of 20 per
class.

The run stopped before packet extraction, CICFlowMeter, or model scoring. The
protocol was not relaxed and no E1/E6 denominator changed. Capture 34-1 was
already examined in an exploratory IoT-23 transfer, so this preflight does not
create an independent confirmatory result. Source, selector, and candidate
manifest hashes are in the [receipt](e6-iot23-capture34-preflight-20261219.json);
candidate flow identities remain local.
