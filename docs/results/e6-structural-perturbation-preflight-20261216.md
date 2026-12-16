# E6 structural perturbation preflight

**Disposition: not run.** This audit checks whether the current pinned local
data can support a stronger packet/flow-valid extension to E6: an intervention
whose perturbed example remains a valid, labeled flow and can be evaluated by
attack family. The faithfulness, agreement, stability, and runtime metrics in
the original E6 plan have already been measured on real anchors and real
neighbors; this preflight does not invalidate those results. It does not create
perturbations or infer new model metrics.

## Available packet sources

- The exact TRUST Lab repository used for external Stage 1 transfer is pinned
  at `c207488ba85804d74ff82413122e9762b7a4c529`. Its tracked tree contains 59
  paths under `Datasets`, `Scripts`, `plots`, plus the README, and **zero
  `.pcap`, `.pcapng` or `.cap` files**. It supplies the session-labeled flow
  CSVs and traffic-generation scripts, not the packet captures. The author
  paper describes PCAP-to-flow processing, while the public repository
  publishes the processed CSV corpus ([paper](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1803271/full),
  [pinned repository](https://github.com/trustlabupct/trustlab_dataset/tree/c207488ba85804d74ff82413122e9762b7a4c529)).
- The local CICIDS2017 packet tree contains one full capture:
  `Tuesday-WorkingHours.pcap` (10 GB), plus the existing 50,000-flow pilot
  capture. The other available artifacts are derived flow CSVs. They do not
  provide full capture coverage for all attack families and sessions.
  A read-only search across the user home outside application/cache folders
  found only those two `.pcap` files; no additional weekday captures were
  available elsewhere on this machine.
- UNB's [CICIDS2017 page](https://www.unb.ca/cic/datasets/ids-2017.html) lists
  the five weekday PCAP sizes and links to the official CICResearch download
  form. That form currently renders a server error and requires registration
  details ([form](https://cicresearch.ca/CICDataset/CIC-IDS-2017/)); no
  credential or alternate authorized download was available in this session.
  No account details were submitted, and no substitute mirror was treated as
  authoritative.
  I also checked the legacy CIC host's published PCAP directory path; it
  redirects through CICResearch and ends at the general UNB datasets page,
  rather than serving a directory listing or capture file
  ([legacy path](http://205.174.165.80/CICDataset/CIC-IDS-2017/PCAPs/)).
- The earlier Tuesday full-capture extraction audit found no complete match
  against the publisher's 77-feature source rows; joins were partial and
  ambiguous. The cited CICIDS2017 reconstruction study explains that the
  publisher's `*_ISCX.csv` extractor was not available in the public source,
  so the exact historical flow/label mapping was not recovered
  ([study](https://www.scitepress.org/PublishedPapers/2022/107740/107740.pdf#page=3),
  [audit report](e6-cicids-pcap-reproduction-pilot.md)).

## Why no score was added

The existing donor and dependency-block runs replace columns in feature
vectors. Even when a hybrid falls within a local P95 distance, that does not
show it obeys packet, protocol, temporal, or cross-feature constraints. The
available captures also do not provide complete, verified per-flow labels for
the original feature rows. Treating those hybrids or partial joins as valid
flow interventions would overstate E6 evidence. The real-neighbor fidelity, agreement, stability and runtime results remain
valid within their stated scope; this audit does not invalidate or replace
them. Median/mode deletion and donor replacements are reported as sensitivity
proxies when they can create hybrid rows, not as physical network-flow
interventions.

## Evidence needed for the stronger extension

Use either (a) the original raw captures plus verifiable session/attack labels
and an extractor/feature version that can be run reproducibly, or (b) a
controlled isolated testbed where packet changes, regenerated flows and labels
can all be verified. Lock the packet-level intervention, excluded/failed
cases, split, model, and scoring rule before examining results. The exact
historical CICIDS CSV mapping is not a prerequisite if the work is clearly
reported as a new capture/extractor protocol and not merged with the existing
E1/E5 metrics.

This is a source-availability and provenance limit, not a missing code toggle.
SOC reviewer ratings remain an optional follow-up and are tracked separately.
