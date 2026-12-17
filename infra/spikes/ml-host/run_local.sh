#!/usr/bin/env bash
# T-INF-005: run the spike image under host-like limits and record boot, warm and OOM results.
# Usage (repo root): infra/spikes/ml-host/run_local.sh [image]
# Writes one JSON line per profile to infra/spikes/ml-host/results/local.jsonl.
# The JWT key and probe token are throwaway values generated per run. They reach Docker through
# the environment (`-e NAME` without a value), so they never appear in argv, and are never printed.
set -euo pipefail
IMAGE="${1:-cs-ml-spike:local}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/results/local.jsonl"
PORT=18081
CONTAINER=cs-spike-run
mkdir -p "$HERE/results"
: > "$OUT"
trap 'docker rm -f "$CONTAINER" >/dev/null 2>&1 || true' EXIT
IMAGE_BYTES="$(docker image inspect "$IMAGE" --format '{{.Size}}')"
IMAGE_ARCH="$(docker image inspect "$IMAGE" --format '{{.Architecture}}')"

# name memory cpus workers
PROFILES=(
  "free-512m-0.1cpu-1w 512m 0.1 1"
  "render-like-512m-0.15cpu-1w 512m 0.15 1"
  "512m-1cpu-1w 512m 1 1"
  "512m-1cpu-2w 512m 1 2"
  "1g-1cpu-1w 1g 1 1"
  "1g-1cpu-2w 1g 1 2"
  "2g-1cpu-2w 2g 1 2"
  "2g-2cpu-2w 2g 2 2"
)

for profile in "${PROFILES[@]}"; do
  read -r name mem cpus workers <<<"$profile"
  echo "=== $name (memory=$mem cpus=$cpus workers=$workers)" >&2
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  ML_SERVICE_JWT_KEY="$(openssl rand -base64 32)"
  SPIKE_TOKEN="$(openssl rand -hex 16)"
  export ML_SERVICE_JWT_KEY SPIKE_TOKEN
  docker run -d --name "$CONTAINER" -p "127.0.0.1:$PORT:8000" \
    --memory="$mem" --memory-swap="$mem" --cpus="$cpus" \
    -e ML_SERVICE_JWT_KEY -e SPIKE_TOKEN -e SPIKE_PROBES=1 -e WEB_CONCURRENCY="$workers" \
    "$IMAGE" >/dev/null
  unset ML_SERVICE_JWT_KEY
  url="http://127.0.0.1:$PORT"
  boot="$(python3 "$HERE/measure.py" boot --url "$url" --label "$name" --workers "$workers" --deadline 300)"
  if grep -q '"ready": true' <<<"$boot"; then
    warm="$(python3 "$HERE/measure.py" warm --url "$url" --label "$name" -n 50)"
  else
    warm='{}'
  fi
  unset SPIKE_TOKEN
  oom="$(docker inspect "$CONTAINER" --format '{{.State.OOMKilled}}')"
  running="$(docker inspect "$CONTAINER" --format '{{.State.Running}}')"
  deaths="$(docker logs "$CONTAINER" 2>&1 | grep -c -iE 'died|killed|exited|Child process' || true)"
  docker rm -f "$CONTAINER" >/dev/null
  python3 - "$name" "$mem" "$cpus" "$workers" "$oom" "$running" "$deaths" "$IMAGE_BYTES" "$IMAGE_ARCH" "$boot" "$warm" >>"$OUT" <<'EOF'
import json, sys
name, mem, cpus, workers, oom, running, deaths, image_bytes, arch, boot, warm = sys.argv[1:]
print(json.dumps({
    "profile": name, "memory": mem, "cpus": float(cpus), "workers": int(workers),
    "image_bytes": int(image_bytes), "image_arch": arch,
    "oom_killed": oom == "true", "running_at_end": running == "true",
    "worker_death_log_lines": int(deaths),
    "boot": json.loads(boot), "warm": json.loads(warm),
}))
EOF
done
echo "results: $OUT" >&2
