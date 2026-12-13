#!/usr/bin/env bash
set -euo pipefail

base_url=${1:-http://127.0.0.1:8000}
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

get() {
  status=$(curl --silent --show-error --max-time 15 \
    --output "$scratch/body" --dump-header "$scratch/headers" \
    --write-out '%{http_code}' "$base_url$1")
  if [[ "$status" != 200 ]]; then
    printf 'Expected HTTP 200 from %s, got %s\n' "$1" "$status" >&2
    exit 1
  fi
}

get /health
jq -e '.status == "ok"' "$scratch/body"

get /
grep -Eiq '^content-type: *text/html' "$scratch/headers"
grep -Eiq "^content-security-policy:.*default-src 'self'" "$scratch/headers"
if grep -Eiq "^content-security-policy:.*'unsafe-(inline|eval)'" "$scratch/headers"; then
  echo 'Unexpected unsafe directive in the CSP' >&2
  exit 1
fi
asset=$(grep -m 1 -oE 'src="/assets/[^"]+\.js"' "$scratch/body")
asset=${asset#src=\"}
get "${asset%\"}"
grep -Eiq '^content-type: *(text|application)/javascript' "$scratch/headers"

get /v1/public/summary
jq -e '.cells | type == "array"' "$scratch/body"
