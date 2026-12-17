#!/usr/bin/env bash
# T-INF-005: run the spike image under host-like limits and record boot, warm and OOM results.
# Usage (repo root): infra/spikes/ml-host/run_local.sh [image]
# Writes one JSON line per profile to infra/spikes/ml-host/results/local.jsonl.
# The JWT key is a throwaway generated per run; it is never printed or stored.
set -euo pipefail
IMAGE="${1:-cs-ml-spike:local}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/results/local.jsonl"
PORT=18081
mkdir -p "$HERE/results"
: > "$OUT"

# name memory cpus workers
PROFILES=(
  "free-512m-0.1cpu-1w 512m 0.1 1"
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
  docker rm -f cs-spike-run >/dev/null 2>&1 || true
  key="$(openssl rand -base64 32)"
  docker run -d --name cs-spike-run -p "$PORT:8000" \
    --memory="$mem" --memory-swap="$mem" --cpus="$cpus" \
    -e ML_SERVICE_JWT_KEY="$key" -e WEB_CONCURRENCY="$workers" \
    "$IMAGE" >/dev/null
  unset key
  boot="$(python3 "$HERE/measure.py" boot --url "http://localhost:$PORT" --label "$name" --deadline 300)"
  if echo "$boot" | grep -q '"ready": true'; then
    warm="$(python3 "$HERE/measure.py" warm --url "http://localhost:$PORT" --label "$name" -n 50)"
  else
    warm='{}'
  fi
  oom="$(docker inspect cs-spike-run --format '{{.State.OOMKilled}}')"
  running="$(docker inspect cs-spike-run --format '{{.State.Running}}')"
  restarts_logged="$(docker logs cs-spike-run 2>&1 | grep -c -iE 'died|killed|exited|Child process' || true)"
  docker rm -f cs-spike-run >/dev/null
  python3 - "$name" "$mem" "$cpus" "$workers" "$oom" "$running" "$restarts_logged" "$boot" "$warm" >>"$OUT" <<'EOF'
import json, sys
name, mem, cpus, workers, oom, running, restarts, boot, warm = sys.argv[1:]
print(json.dumps({
    "profile": name, "memory": mem, "cpus": float(cpus), "workers": int(workers),
    "oom_killed": oom == "true", "running_at_end": running == "true",
    "worker_death_log_lines": int(restarts),
    "boot": json.loads(boot), "warm": json.loads(warm),
}))
EOF
done
echo "results: $OUT" >&2
