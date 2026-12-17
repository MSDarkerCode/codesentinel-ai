#!/usr/bin/env bash
# Fresh-clone check for the local stack (NFR-PORT-01, NFR-PORT-02, AC-F11-1, US-044).
#
# Clones the repository into a temporary directory, creates a .env there, times
# `docker compose up -d --wait`, probes every service and checks the images. It uses its own
# compose project (cs-smoke), its own host ports and its own volumes, so it never touches your
# normal stack, and it always cleans up (containers, volumes, images, the temporary clone).
#
# Usage: infra/scripts/smoke.sh [--working-tree] [--cold] [--budget SECONDS]
#   --working-tree  copy tracked and untracked (non-ignored) files instead of cloning HEAD,
#                   to test changes that are not committed yet
#   --cold          build every image with --no-cache and --pull before `up`; the build time is
#                   part of the total. (Base images already on this machine are not re-downloaded.)
#   --budget N      time budget in seconds (default 180). Over budget is reported; the exit code
#                   is non-zero only with SMOKE_ENFORCE_BUDGET=1.
# Requires Docker with Compose v2, git, curl, openssl.
set -uo pipefail

PROJECT="cs-smoke"
BUDGET=180
COLD=0
WORKING_TREE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --working-tree) WORKING_TREE=1 ;;
    --cold) COLD=1 ;;
    --budget) shift; BUDGET="${1:?--budget needs a number}" ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 64 ;;
  esac
  shift
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/cs-smoke.XXXXXX")"
REPO="$TMP/repo"
STATS="$TMP/stats.log"
SAMPLER_PID=""
FAILURES=0

# Host ports for this run only, away from the defaults so a running dev stack does not clash.
export WEB_PORT=13000 GATEWAY_PORT=18080 ML_PORT=18000 MONGO_PORT=27117 REDIS_PORT=16379
export OTEL_GRPC_PORT=14317 OTEL_HTTP_PORT=14318
GIT_SHA="$(git -C "$ROOT" rev-parse --short HEAD)"; export GIT_SHA
BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"; export BUILT_AT

dc() { docker compose -p "$PROJECT" -f "$REPO/infra/docker-compose.yml" "$@"; }

cleanup() {
  status=$?
  trap - EXIT INT TERM
  [ -n "$SAMPLER_PID" ] && kill "$SAMPLER_PID" 2>/dev/null
  if [ -f "$REPO/infra/docker-compose.yml" ]; then
    dc down --volumes --rmi local --remove-orphans >/dev/null 2>&1
  fi
  rm -rf "$TMP"
  exit "$status"
}
trap cleanup EXIT INT TERM

pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
check() { # check "description" command...
  desc="$1"; shift
  if "$@" >/dev/null 2>&1; then pass "$desc"; else fail "$desc"; fi
}
check_not() { # passes when the command fails (the positive checks above prove exec itself works)
  desc="$1"; shift
  if "$@" >/dev/null 2>&1; then fail "$desc"; else pass "$desc"; fi
}

for port in "$WEB_PORT" "$GATEWAY_PORT" "$ML_PORT" "$MONGO_PORT" "$REDIS_PORT"; do
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    echo "Port $port is already in use; stop whatever uses it and re-run." >&2
    exit 70
  fi
done

echo "== Fresh copy ($( [ "$WORKING_TREE" = 1 ] && echo "working tree" || echo "HEAD $GIT_SHA" ))"
mkdir -p "$REPO"
if [ "$WORKING_TREE" = 1 ]; then
  git -C "$ROOT" ls-files -co --exclude-standard -z | tar -C "$ROOT" --null -T - -cf - | tar -C "$REPO" -xf -
else
  git clone --quiet --no-hardlinks "$ROOT" "$REPO" && git -C "$REPO" checkout --quiet "$(git -C "$ROOT" rev-parse HEAD)"
fi || { echo "could not create the fresh copy" >&2; exit 1; }
[ ! -e "$REPO/.env" ] || { echo "the fresh copy already has a .env" >&2; exit 1; }
"$REPO/infra/scripts/init-env.sh" "$REPO" >/dev/null || exit 1

# Memory sampler: one `docker stats` sample every few seconds while the stack comes up.
(
  while :; do
    ids="$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT")"
    [ -n "$ids" ] && docker stats --no-stream --format '{{.Name}}|{{.MemUsage}}' $ids >>"$STATS" 2>/dev/null && echo "--" >>"$STATS"
    sleep 1
  done
) &
SAMPLER_PID=$!

START=$SECONDS
BUILD_SECS=0
if [ "$COLD" = 1 ]; then
  echo "== Cold build (--no-cache --pull)"
  b=$SECONDS
  dc build --no-cache --pull >"$TMP/build.log" 2>&1 || { tail -30 "$TMP/build.log"; echo "build failed" >&2; exit 1; }
  BUILD_SECS=$((SECONDS - b))
fi
echo "== docker compose up -d --wait"
u=$SECONDS
dc up -d --wait --wait-timeout 300 >"$TMP/up.log" 2>&1 || { tail -40 "$TMP/up.log"; echo "up failed" >&2; exit 1; }
UP_SECS=$((SECONDS - u))
TOTAL=$((SECONDS - START))
sleep 3

echo "== Service probes"
check "gateway /healthz is 200" curl -fsS --max-time 5 "http://127.0.0.1:$GATEWAY_PORT/healthz"
check "ml /healthz is 200" curl -fsS --max-time 5 "http://127.0.0.1:$ML_PORT/healthz"
check "web / is 200" curl -fsS --max-time 5 "http://127.0.0.1:$WEB_PORT/"
check "ml rejects a request without a service JWT (401)" \
  test "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://127.0.0.1:$ML_PORT/v1/models")" = 401
check "mongo is PRIMARY of rs0" \
  test "$(dc exec -T mongo mongosh --quiet --eval 'rs.status().myState')" = 1
check "redis answers PING" test "$(dc exec -T redis redis-cli ping)" = PONG
check "redis maxmemory policy is noeviction" \
  test "$(dc exec -T redis redis-cli config get maxmemory-policy | tail -1)" = noeviction

echo "== Network isolation"
tcp() { # tcp SERVICE HOST PORT -> exit 0 when connect succeeds
  dc exec -T "$1" node -e "
    const s = require('node:net').connect({ host: '$2', port: $3, timeout: 3000 });
    s.on('connect', () => process.exit(0));
    s.on('error', () => process.exit(1));
    s.on('timeout', () => process.exit(1));"
}
check "gateway reaches redis" tcp gateway redis 6379
check "gateway reaches mongo" tcp gateway mongo 27017
check "gateway reaches ml" tcp gateway ml 8000
check "web reaches gateway" tcp web gateway 8080
check_not "web cannot reach ml" tcp web ml 8000
check_not "web cannot reach mongo" tcp web mongo 27017
check_not "web cannot reach redis" tcp web redis 6379

echo "== Images (NFR-PORT-02, DK-1..DK-8)"
for svc in gateway ml web; do
  image="$PROJECT-$svc"
  check "$svc runs as UID 10001" test "$(docker image inspect "$image" --format '{{.Config.User}}')" = 10001
  check "$svc has a HEALTHCHECK" test "$(docker image inspect "$image" --format '{{if .Config.Healthcheck}}yes{{end}}')" = yes
  check "$svc image holds no .env* file" \
    test -z "$(docker run --rm --entrypoint sh "$image" -c 'find / \( -path /proc -o -path /sys \) -prune -o -name ".env*" -print 2>/dev/null')"
  check "$svc container is read-only" \
    test "$(docker inspect "$(dc ps -q "$svc")" --format '{{.HostConfig.ReadonlyRootfs}}')" = true
  printf '        %s image size: %s MB\n' "$svc" "$(( $(docker image inspect "$image" --format '{{.Size}}') / 1000000 ))"
done

kill "$SAMPLER_PID" 2>/dev/null; SAMPLER_PID=""

echo "== Peak memory (docker stats, sampled while starting and idle)"
awk -F'|' '
  function mib(s,   v, u) { split(s, p, " "); v = p[1]; u = v; gsub(/[0-9.]/, "", u); gsub(/[A-Za-z]/, "", v)
    return (u == "GiB") ? v * 1024 : (u == "KiB") ? v / 1024 : (u == "B") ? v / 1048576 : v }
  $0 == "--" { if (sum > peak) peak = sum; sum = 0; next }
  { m = mib($2); sum += m; if (m > top[$1]) top[$1] = m }
  END { if (sum > peak) peak = sum
        for (n in top) printf "        %-28s %7.1f MiB\n", n, top[n]
        printf "        %-28s %7.1f MiB (sum of samples, peak)\n", "STACK TOTAL", peak }' "$STATS" | sort

echo "== Result"
printf '  build (cold only): %ss | up --wait: %ss | total: %ss | budget: %ss\n' "$BUILD_SECS" "$UP_SECS" "$TOTAL" "$BUDGET"
OVER=0
if [ "$TOTAL" -gt "$BUDGET" ]; then OVER=1; printf '  OVER BUDGET by %ss\n' "$((TOTAL - BUDGET))"; else printf '  within budget\n'; fi
if [ "$FAILURES" -gt 0 ]; then printf '  %s check(s) failed\n' "$FAILURES"; exit 1; fi
if [ "$OVER" = 1 ] && [ "${SMOKE_ENFORCE_BUDGET:-0}" = 1 ]; then exit 2; fi
exit 0
