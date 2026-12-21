# CICIoMT2024 official download form recheck

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Official link from the [UNB dataset page](https://www.unb.ca/cic/datasets/iomt-dataset-2024.html): https://cicresearch.ca/IOTDataset/CICIoMT2024/
- Command: `curl -L --max-time 30 -sS -D .local/runs/ciciomt-download-form-20261221.headers -o .local/runs/ciciomt-download-form-20261221.html -w 'http=%{http_code} bytes=%{size_download} final=%{url_effective}\\n' https://cicresearch.ca/IOTDataset/CICIoMT2024/`
- Result: HTTP 200, 10,535 bytes; response SHA-256 `6df6a49b408a057ac2e43fcb76d8745e92ce40ab7500d66d5fcbf6d95c35a67e`.
- The page still displays “Server error. Please try again later.” above fields requesting first name, last name, email, organization, job title, and country. No archive URL or PCAP was returned.
- The response hash matches the 18/20 December checks. No download or model scoring was performed. The official test PCAP remains unavailable in the workspace; a user-provided official archive is required for the pre-registered hash inventory and transfer preflight.
- Raw response and headers remain under ignored `.local/runs/`; they are not included in Git.
