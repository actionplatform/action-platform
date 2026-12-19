#!/bin/sh
set -eu

usage() {
  echo "usage: deploy-compose.sh API_VERSION WEB_VERSION TARGET..." >&2
  echo "TARGET is HOST,COMPOSE_ID[,KEY_ENV]; KEY_ENV defaults to DOKPLOY_API_KEY" >&2
  exit 1
}

[ "$#" -ge 3 ] || usage

api="$1"
web="$2"
shift 2

here="$(cd "$(dirname "$0")" && pwd)"
env_file="${DOKPLOY_ENV_FILE:-$HOME/.env}"
logs="$(mktemp -d)"
pids=""
count=0

for target in "$@"; do
  host="$(printf '%s' "$target" | cut -d, -f1)"
  compose_id="$(printf '%s' "$target" | cut -d, -f2)"
  key_env="$(printf '%s' "$target" | cut -s -d, -f3)"

  [ -n "$host" ] && [ -n "$compose_id" ] || usage

  count=$((count + 1))
  python3 "$here/dokploy/deploy.py" \
    --host "$host" \
    --compose-id "$compose_id" \
    --key-env "${key_env:-DOKPLOY_API_KEY}" \
    --env-file "$env_file" \
    --api "$api" \
    --web "$web" \
    --apply >"$logs/$count.log" 2>&1 &
  pids="$pids $!:$count"
done

status=0

for entry in $pids; do
  if ! wait "${entry%%:*}"; then
    status=1
  fi
done

for log in "$logs"/*.log; do
  tail -n 1 "$log"
done

exit "$status"
