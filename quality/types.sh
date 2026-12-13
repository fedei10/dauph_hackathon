#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
(cd backend && .venv/bin/python -m tests.export_schema) > "$tmp/api.json"
frontend/node_modules/.bin/openapi-typescript "$tmp/api.json" -o "$tmp/generated.ts"
if [[ ${1:-} == --check ]]; then
  diff -u frontend/lib/generated.ts "$tmp/generated.ts"
else
  cp "$tmp/generated.ts" frontend/lib/generated.ts
fi
