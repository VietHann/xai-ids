#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

usage() {
    cat <<'EOF'
Usage:
  scripts/local.sh build [core|benchmark]
  scripts/local.sh run COMMAND [ARG ...]

The default image is xai-ids:core. Use XAI_IMAGE=xai-ids:benchmark for E1 neural models.
XAI_DATA_DIR and XAI_WORK_DIR select host directories mounted at /data and /work.
XAI_THREADS and XAI_MEMORY default to 2 and 7g.
EOF
}

case "${1:-}" in
    build)
        target=${2:-core}
        if [[ $# -gt 2 || ( "$target" != core && "$target" != benchmark ) ]]; then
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

exec docker run --rm --init -i --network none --cpus "$threads" --memory "${XAI_MEMORY:-7g}" \
    --user "$(id -u):$(id -g)" --workdir /workspace \
    --mount "type=bind,source=$repo,target=/workspace,readonly" \
    --mount "type=bind,source=$data,target=/data,readonly" \
    --mount "type=bind,source=$work,target=/work" \
    -e HOME=/tmp -e MPLCONFIGDIR=/tmp/matplotlib -e NUMBA_CACHE_DIR=/tmp/numba \
    -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 \
    -e "OMP_NUM_THREADS=$threads" -e "OPENBLAS_NUM_THREADS=$threads" -e "MKL_NUM_THREADS=$threads" \
    -e "LOKY_MAX_CPU_COUNT=$threads" -e "TF_NUM_INTRAOP_THREADS=$threads" -e TF_NUM_INTEROP_THREADS=1 \
    "${XAI_IMAGE:-xai-ids:core}" "$@"
