#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
"${UV:-uv}" run --project backend --no-sync python scripts/export_openapi.py > "$scratch/openapi.json"
web/node_modules/.bin/openapi-typescript "$scratch/openapi.json" --output "$scratch/generated.ts"
if [[ ${1:-} == --check ]]; then
  diff -u web/src/api/generated.ts "$scratch/generated.ts"
  echo 'OpenAPI generated types: PASS'
else
  cp "$scratch/generated.ts" "${1:-web/src/api/generated.ts}"
fi
