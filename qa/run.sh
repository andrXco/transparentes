#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
project="trazaqa$(date +%s)$RANDOM"
dc() { docker compose -p "$project" -f compose.yaml -f qa/compose.yaml "$@"; }
runner() { dc run -T --rm --no-deps runner "$@"; }
cli() { dc exec -T api python -m app.cli "$@"; }
trap 'dc down -v --remove-orphans --rmi local' EXIT
export QA_TOKEN QA_KEY QA_PUBLIC=""
QA_TOKEN=$(openssl rand -hex 32)
QA_KEY=$(openssl rand -hex 32)
dc build api runner
QA_PUBLIC=$(runner python check.py key)
dc up -d --wait api
for city in 66001 76001 17001; do cli demo seed --city "$city"; done
cli analytics refresh
dc up -d chrome
dc exec -T api python -c '
import os, sqlite3
from app.config import Settings
from app.identity import SyntheticIdentity, identity_key
identity = SyntheticIdentity(country="CO", document_type="CC", document_number="DEMO-PEREIRA-01")
_, digest = identity_key(identity, Settings())
db = sqlite3.connect(os.environ["TRANSPARENTES_DATABASE_PATH"])
print(db.execute("SELECT case_id FROM support JOIN merchant ON merchant.id=support.merchant_id WHERE identity_digest=? AND status=?", (digest,"delivered")).fetchone()[0])
' | runner python check.py run
dc stop chrome
docker logs "$(dc ps -q api)" 2>&1 | runner python check.py logs
result=0
runner python check.py prepare
runner locust -f load.py --headless -u 20 -r 5 -t 25s --only-summary --exit-code-on-error 1 || result=$?
container=$(dc ps -q api)
dc restart api
for attempt in {1..30}; do
  if [[ $(docker inspect -f '{{.State.Health.Status}}' "$container") == healthy ]]; then break; fi
  sleep 1
done
test "$(docker inspect -f '{{.State.Health.Status}}' "$container")" = healthy
runner python check.py restart
docker logs "$container" 2>&1 | runner python check.py logs
cli integrity verify
cli integrity checkpoint export --output /tmp/qa.json
dc exec -T api cat /tmp/qa.json | runner python check.py sign | dc exec -T api sh -c 'cat >/tmp/qa.sig'
cli integrity checkpoint verify --manifest /tmp/qa.json --signature /tmp/qa.sig
exit "$result"
