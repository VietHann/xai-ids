# Full software suite after controlled PCAP testbench

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **283 passed, 4 warnings, 58.98 seconds**.
- Environment: pinned `xai-ids:core` Docker image, CPU, network disabled.
- Added coverage: deterministic packet/label generation, class and split counts,
  one-to-one source-port keys, PCAP header/record integrity, and the declared
  label-preserving burst rule.
- Existing warnings: SciPy sparse import deprecation and TabNet CPU/best-weight
  notices. No test failed.

This is a software regression result. It does not establish model quality,
independent capture validity, SOC utility, or deployment readiness.
