# CIC-DDoS2019 PCAP access audit (21/12/2026)

## Scope

Check whether CIC-DDoS2019 can supply a new PCAP-based transfer preflight for
the frozen CICIDS E1 Stage 1 bundles. This was an access and metadata audit only:
no archive, parquet, CSV row, label, or model score was downloaded/read.

## Official source

The [UNB publisher page](https://www.unb.ca/cic/datasets/ddos-2019.html)
describes raw PCAP, CICFlowMeter-V3 flow CSVs, labels joined using timestamps
and network tuple, and separately recorded collection days. It allows use and
redistribution with citation. Its current [download portal](https://cicresearch.ca/CICDataset/CICDDoS2019/)
shows a server-error form. Direct requests to the former `Dataset/CSVs/` and
`Dataset/PCAPs/` directory paths redirect to the UNB index rather than files.

## Mirror inventory

The public Kaggle `dhoogla/cicddos2019` metadata reports a 17-file parquet
inventory with train/test files for attack names (for example DNS, LDAP,
MSSQL, NTP, NetBIOS, Portmap, SNMP, SYN, TFTP, UDP and UDPLag); it lists no
benign file. The mirror is marked CC BY-NC-SA 4.0. The Mendeley Data V1 page
reports one 147 MB aggregate CSV under CC BY 4.0, but does not provide the raw
PCAP capture set needed to audit feature extraction and label alignment. These
mirror descriptions do not establish a two-class, capture-keyed PCAP holdout.

## Decision

CIC-DDoS2019 was not downloaded or scored. The official PCAP/CSV release is
inaccessible through its current portal, while the checked mirror inventories
are not sufficient for the planned normal/attack capture-level preflight. The
candidate remains outside the E1 denominator. Reconsider only if the official
PCAP release becomes available or a fully documented capture-keyed source is
provided.

## Receipt

- Checked: `2026-12-21T03:47:23Z` (official portal and direct directory routes).
- Kaggle metadata endpoint: public dataset file inventory only; no file body.
- No form submission, personal data, archive/row read, training, or scoring.
