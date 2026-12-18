#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

usage() {
    cat <<'EOF'
Usage:
  scripts/local.sh build [core|benchmark|packet|cicids-day]
  scripts/local.sh run COMMAND [ARG ...]
  scripts/local.sh xai-status /work/JOB.json
  scripts/local.sh xai-stop /work/JOB.json

The default image is xai-ids:core. Use XAI_IMAGE=xai-ids:benchmark for E1 neural models,
or XAI_IMAGE=xai-ids:packet to run the full suite including optional PCAP packetization tests.
XAI_DATA_DIR and XAI_WORK_DIR select host directories mounted at /data and /work.
XAI_THREADS and XAI_MEMORY default to 2 and 7g.
EOF
}

case "${1:-}" in
    build)
        target=${2:-core}
        if [[ $# -gt 2 || ( "$target" != core && "$target" != benchmark && "$target" != packet && "$target" != cicids-day ) ]]; then
            usage >&2
            exit 2
        fi
        exec docker build --load --file "$repo/Dockerfile.local" --target "$target" --tag "xai-ids:$target" "$repo"
        ;;
    run)
        shift
        if [[ $# -eq 0 ]]; then
            usage >&2
            exit 2
        fi
        ;;
    xai-status|xai-stop)
        action=${1#xai-}
        shift
        if [[ $# -ne 1 ]]; then
            usage >&2
            exit 2
        fi
        work=${XAI_WORK_DIR:-"$repo/.local/runs"}
        mkdir -p -- "$work"
        work=$(cd -- "$work" && pwd -P)
        case "$1" in
            /work/*) status="$work/${1#/work/}" ;;
            *) printf '%s\n' 'Job path must be under /work (for example /work/demo/job.json).' >&2; exit 2 ;;
        esac
        exec python3 "$repo/scripts/core_xai_jobs.py" "$action" --status "$status"
        ;;
    -h|--help)
        usage
        exit 0
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac

data=${XAI_DATA_DIR:-"$repo/.local/data"}
work=${XAI_WORK_DIR:-"$repo/.local/runs"}
threads=${XAI_THREADS:-2}
if [[ ! "$threads" =~ ^[1-9][0-9]*$ ]]; then
    printf '%s\n' 'XAI_THREADS must be a positive integer.' >&2
    exit 2
fi
mkdir -p -- "$data" "$work"
data=$(cd -- "$data" && pwd -P)
work=$(cd -- "$work" && pwd -P)
if [[ "$work" == "$repo" || "$repo" == "$work/"* || "$work" == "$data" || "$work" == "$data/"* || "$data" == "$work/"* ]]; then
    printf '%s\n' 'Select a work directory separate from the source root and the data tree.' >&2
    exit 2
fi

image=${XAI_IMAGE:-xai-ids:core}
async_status=''
args=("$@")
for arg in "${args[@]}"; do
    if [[ "$arg" == --async-xai ]]; then
        async_status=1
    fi
done

if [[ -n "$async_status" ]]; then
    for ((index=0; index<${#args[@]}; index++)); do
        if [[ "${args[index]}" == --job-status-json && $((index + 1)) -lt ${#args[@]} ]]; then
            status_arg=${args[index+1]}
            break
        fi
    done
    if [[ "${status_arg:-}" != /work/* ]]; then
        printf '%s\n' 'Async XAI requires --job-status-json under /work (for example /work/demo/job.json).' >&2
        exit 2
    fi
    relative=${status_arg#/work/}
    host_status="$work/$relative"
    if [[ -e "$host_status" || -L "$host_status" ]]; then
        printf 'Job status already exists: %s\n' "$status_arg" >&2
        exit 2
    fi
    container="xaiids-async-$(date +%s)-$$-$RANDOM"
    docker run --rm --init -d --name "$container" --network none --cpus "$threads" --memory "${XAI_MEMORY:-7g}" \
        --user "$(id -u):$(id -g)" --workdir /workspace \
        --mount "type=bind,source=$repo,target=/workspace,readonly" \
        --mount "type=bind,source=$data,target=/data,readonly" \
        --mount "type=bind,source=$work,target=/work" \
        -e HOME=/tmp -e MPLCONFIGDIR=/tmp/matplotlib -e NUMBA_CACHE_DIR=/tmp/numba \
        -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 -e "XAI_ASYNC_CONTAINER=$container" \
        -e "OMP_NUM_THREADS=$threads" -e "OPENBLAS_NUM_THREADS=$threads" -e "MKL_NUM_THREADS=$threads" \
        -e "LOKY_MAX_CPU_COUNT=$threads" -e "TF_NUM_INTRAOP_THREADS=$threads" -e TF_NUM_INTEROP_THREADS=1 \
        "$image" "$@" >/dev/null
    exec python3 "$repo/scripts/core_xai_jobs.py" wait --status "$host_status" --container "$container"
fi

exec docker run --rm --init -i --network none --cpus "$threads" --memory "${XAI_MEMORY:-7g}" \
    --user "$(id -u):$(id -g)" --workdir /workspace \
    --mount "type=bind,source=$repo,target=/workspace,readonly" \
    --mount "type=bind,source=$data,target=/data,readonly" \
    --mount "type=bind,source=$work,target=/work" \
    -e HOME=/tmp -e MPLCONFIGDIR=/tmp/matplotlib -e NUMBA_CACHE_DIR=/tmp/numba \
    -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 \
    -e "OMP_NUM_THREADS=$threads" -e "OPENBLAS_NUM_THREADS=$threads" -e "MKL_NUM_THREADS=$threads" \
    -e "LOKY_MAX_CPU_COUNT=$threads" -e "TF_NUM_INTRAOP_THREADS=$threads" -e TF_NUM_INTEROP_THREADS=1 \
    "$image" "$@"
