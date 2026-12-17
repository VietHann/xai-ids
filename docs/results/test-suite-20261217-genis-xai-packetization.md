# Full software suite after GeNIS original-anchor TreeSHAP diagnostic

- Latest rerun: **341 passed, 4 warnings, 52.05 seconds** on 17 December 2026.
- Command: `scripts/local.sh run env PYTHONPATH=/workspace:/workspace/Framework:/workspace/scripts:/workspace/.local/tools/scapy-2.8.0 pytest -q -p no:cacheprovider` with `XAI_IMAGE=xai-ids:benchmark`, `XAI_THREADS=2`.
- Runtime: Docker Linux x86_64, Python 3.12.16, CPU.
- Includes the full prior suite, all five packetization pipeline tests, and one new TreeSHAP anchor helper test. The helper test verifies feature ordering, deterministic top-five ranking and raw-margin additivity.
- The full real-data runner separately completed 20 original capture flows × 5 source-model seeds (**100 TreeSHAP explanations**); all strict original/full-capture feature joins and frozen score replays matched, with maximum absolute additivity error **3.4417×10⁻¹⁴**. It did not compute XAI on packetized variants.
- The first container invocation omitted the vendored Scapy path and reported 336 passed/1 skipped. The recorded rerun includes the Scapy path from the prior suite command and confirms 341 passed.

The suite verifies software behavior; it does not establish independent capture validity, per-flow label adjudication, XAI faithfulness, analyst utility, production performance, or an operational SLA.
