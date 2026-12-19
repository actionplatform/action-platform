#!/bin/sh
set -eu

component="${2:-}"

case "$component" in
  api|web) ;;
  *) echo "component must be api or web, got '$component'" >&2; exit 1 ;;
esac

matrix() {
  if [ "$component" = api ]; then
    printf '%s' '[{"image":"api","target":"api","plugins":"all","suffix":""},{"image":"worker","target":"worker","plugins":"all","suffix":""},{"image":"api","target":"api","plugins":"none","suffix":"-core"},{"image":"worker","target":"worker","plugins":"none","suffix":"-core"}]'
  else
    printf '%s' '[{"image":"web","target":"","plugins":"all","suffix":""}]'
  fi
}

context() {
  if [ "$component" = api ]; then
    paths="action_platform apps/api deploy/Dockerfile.api deploy/plugin_requirements.py pyproject.toml poetry.lock README.md LICENSE .dockerignore"
  else
    paths="apps/web deploy/Dockerfile.web .dockerignore"
  fi

  for path in $paths; do
    printf '%s %s\n' "$path" "$(git rev-parse "HEAD:$path")"
  done | sha256sum | cut -c1-16
}

case "${1:-}" in
  matrix) matrix ;;
  context) context ;;
  *) echo "usage: images.sh matrix|context api|web" >&2; exit 1 ;;
esac
