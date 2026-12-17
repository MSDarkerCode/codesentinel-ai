#!/usr/bin/env bash
# Local quality gate. Runs only the checks whose apps/scripts exist yet, so it works from Sprint 1 on.
#   tools/dev/verify.sh quick   lint + typecheck + unit tests            (every change, ~2-5 min)
#   tools/dev/verify.sh full    quick + integration + contract + golden  (before finishing a task; needs Docker)
#   tools/dev/verify.sh e2e     full + Docker Compose stack + Playwright smoke (tasks touching apps/**)
# Exit code is non-zero on the first failing step. Output ends with a summary block for the handoff note.
set -uo pipefail
LEVEL="${1:-quick}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
PASS=(); FAIL=(); SKIP=()

run() { # name, command...
  local name="$1"; shift
  echo -e "\n=== $name: $*"
  if "$@"; then PASS+=("$name"); else FAIL+=("$name"); summary; exit 1; fi
}
skip() { SKIP+=("$1 ($2)"); }
summary() {
  echo -e "\n===== verify ($LEVEL) summary ====="
  echo "passed:  ${PASS[*]:-none}"
  echo "failed:  ${FAIL[*]:-none}"
  echo "skipped: ${SKIP[*]:-none}"
}
has_script() { [ -f package.json ] && node -e "process.exit(require('./package.json').scripts?.['$1']?0:1)" 2>/dev/null; }

# --- delivery data is always checked
run "task-data" python3 tools/delivery/build_delivery.py --check

# --- Node workspaces (web, gateway, packages)
if [ -f package.json ]; then
  for s in lint typecheck test; do
    if has_script "$s"; then run "node:$s" pnpm run "$s"; else skip "node:$s" "no root script"; fi
  done
else
  skip "node" "no package.json yet (before T-INF-001)"
fi

# --- Python ML service
if [ -f apps/ml/pyproject.toml ]; then
  run "ml:ruff" bash -c "cd apps/ml && uv run ruff check . && uv run ruff format --check ."
  run "ml:mypy" bash -c "cd apps/ml && uv run mypy app"
  run "ml:unit" bash -c "cd apps/ml && uv run pytest tests/unit -q"
else
  skip "ml" "no apps/ml/pyproject.toml yet"
fi

# --- Python research workspace (uses apps/ml as an editable dependency)
if [ -f ml-research/pyproject.toml ]; then
  run "research:ruff" bash -c "cd ml-research && uv run ruff check . && uv run ruff format --check ."
  run "research:mypy" bash -c "cd ml-research && uv run mypy tests"
  run "research:test" bash -c "cd ml-research && uv run pytest -q"
else
  skip "research" "no ml-research/pyproject.toml yet"
fi

if [ "$LEVEL" = "full" ] || [ "$LEVEL" = "e2e" ]; then
  if ! docker info >/dev/null 2>&1; then
    skip "integration" "Docker not running"; summary; echo "Start Docker Desktop and re-run."; exit 2
  fi
  for s in test:int test:contract; do
    if has_script "$s"; then run "node:$s" pnpm run "$s"; else skip "node:$s" "no root script"; fi
  done
  if [ -f apps/ml/pyproject.toml ]; then
    for d in api contract golden; do
      if [ -d "apps/ml/tests/$d" ]; then run "ml:$d" bash -c "cd apps/ml && uv run pytest tests/$d -q"; else skip "ml:$d" "no tests/$d"; fi
    done
  fi
  if command -v gitleaks >/dev/null 2>&1; then run "secrets" gitleaks detect --source . --no-banner; else skip "secrets" "gitleaks not installed"; fi
fi

if [ "$LEVEL" = "e2e" ]; then
  if [ -f infra/docker-compose.test.yml ] && has_script "e2e:smoke"; then
    run "stack:up" docker compose -f infra/docker-compose.test.yml up -d --build --wait
    run "e2e:smoke" pnpm run e2e:smoke
    docker compose -f infra/docker-compose.test.yml down -v >/dev/null 2>&1
  else
    skip "e2e" "no infra/docker-compose.test.yml or e2e:smoke script yet"
  fi
fi

summary
