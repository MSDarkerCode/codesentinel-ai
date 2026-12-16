#!/usr/bin/env bash
# PostToolUse hook: format the file Claude just edited. Silent no-op when a formatter isn't installed yet.
input="$(cat)"
f="$(printf '%s' "$input" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)"
[ -z "$f" ] || [ ! -f "$f" ] && exit 0
case "$f" in
  */docs/*|*.md) exit 0 ;;  # never reformat specs or markdown
  *.ts|*.tsx|*.js|*.mjs|*.cjs|*.json|*.css|*.yaml|*.yml)
    [ -x node_modules/.bin/prettier ] && node_modules/.bin/prettier --write --ignore-unknown "$f" >/dev/null 2>&1 ;;
  *.py)
    command -v uv >/dev/null 2>&1 && [ -f apps/ml/pyproject.toml ] && (uv run --project apps/ml ruff format "$f" >/dev/null 2>&1 && uv run --project apps/ml ruff check --fix "$f" >/dev/null 2>&1) ;;
esac
exit 0
