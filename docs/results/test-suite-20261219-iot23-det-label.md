# Full regression receipt: IoT-23 legacy label schema

- Source base: `3cb2d96` plus the working tree changes recorded in this receipt.
- Container image: `xai-ids:packet`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider -rs`.
- Result: **399 passed, 0 skipped, 5 warnings in 50.22 seconds**.
- The new selector regression confirms legacy CTU `det_label` maps to the canonical `detailed-label` field. The full suite includes the preexisting IoT-23 v2 `detailedlabel` alias check.
- Warning set matches the earlier full suite: upstream SciPy sparse import deprecation, two TabNet best-weight notices, and two CPU device notices.

A separate selector-only run completed **4 passed in 0.09 seconds**. An initial invocation with the default `core` image produced 393 passed and one optional skip; it was not the full packet-enabled suite. The accepted full-suite result above explicitly uses the `packet` image.
