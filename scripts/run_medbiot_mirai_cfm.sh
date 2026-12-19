#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
data=${MEDBIOT_DATA_DIR:-"$repo/.local/data/medbiot-mirai-lock-20261220"}
out=${MEDBIOT_RUN_DIR:-"$repo/.local/runs/medbiot-mirai-lock-20261220"}
cfm=${CFM4_DIR:-"$repo/.local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0"}
image=${CFM_IMAGE:-xai-ids:cyberflow-cfm}
expected_image_id=sha256:c6e149df9487c5bb77baf7bf23592e35fc3ac64e5ad186870c0310c9a8e042ec

for capture in mirai_leg_lock mirai_mal_CC_lock; do
    test -s "$data/$capture.pcap"
done
test -x "$cfm/bin/cfm"
actual_image_id=$(docker image inspect --format '{{.Id}}' "$image")
if [[ "$actual_image_id" != "$expected_image_id" ]]; then
    printf 'CFM image mismatch: expected %s, got %s\n' "$expected_image_id" "$actual_image_id" >&2
    exit 2
fi
mkdir -p "$out"
data=$(cd -- "$data" && pwd -P)
out=$(cd -- "$out" && pwd -P)
cfm=$(cd -- "$cfm" && pwd -P)

docker run --rm --init --network none --cpus 2 --memory 7g \
    --mount "type=bind,source=$data,target=/data,readonly" \
    --mount "type=bind,source=$out,target=/out" \
    --mount "type=bind,source=$cfm,target=/cfm,readonly" \
    "$image" /bin/bash -lc '
set -euo pipefail
mkdir -p /out/cfm-staging/bin/logs /out/cfm-output/mirai_leg_lock /out/cfm-output/mirai_mal_CC_lock
cp -a /cfm/. /out/cfm-staging/
cd /out/cfm-staging/bin
java -version > /out/java-version.txt 2>&1
./cfm /data/mirai_leg_lock.pcap /out/cfm-output/mirai_leg_lock > /out/mirai_leg_lock-cfm.log 2>&1
./cfm /data/mirai_mal_CC_lock.pcap /out/cfm-output/mirai_mal_CC_lock > /out/mirai_mal_CC_lock-cfm.log 2>&1
sha256sum ../lib/CICFlowMeter-4.0.jar ../lib/native/libjnetpcap.so > /out/extractor-sha256.txt
'
