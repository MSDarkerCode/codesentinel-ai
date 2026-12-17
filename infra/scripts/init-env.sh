#!/usr/bin/env bash
# Creates the local .env for Docker Compose from .env.example, with a generated
# ML_SERVICE_JWT_KEY. Never overwrites an existing .env, never prints the key, mode 600.
# Usage: infra/scripts/init-env.sh [target-dir]   (default: the repository root)
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
target="${1:-$root}"
example="$target/.env.example"
[ -f "$example" ] || example="$root/.env.example"
env_file="$target/.env"

if [ -e "$env_file" ]; then
  echo ".env already exists: left unchanged."
  exit 0
fi

key="$(openssl rand -base64 32)"

# umask makes the file 600 from the moment it exists; noclobber makes creation fail instead of
# overwriting if another process created .env in the meantime.
umask 077
(
  set -o noclobber
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      ML_SERVICE_JWT_KEY=*) printf '%s\n' "ML_SERVICE_JWT_KEY=$key" ;;
      *) printf '%s\n' "$line" ;;
    esac
  done < "$example" > "$env_file"
)
chmod 600 "$env_file"

echo "Created $env_file with a generated ML_SERVICE_JWT_KEY (not shown)."
