#!/bin/sh
# Railway entrypoint. Runs on a single replica, so migrations and the
# idempotent demo seed run here, before the server, with no race.
set -eu

state=/var/lib/transparentes
install -d -o 10001 -g 10001 "$state" "$state/sqlite"
install -d -o 10001 -g 10001 -m 0750 "$state/evidence"
chown -R 10001:10001 "$state"

exec setpriv --reuid=10001 --regid=10001 --clear-groups sh -eu -c '
  alembic upgrade head
  if [ "${TRANSPARENTES_DEMO_SEED:-0}" = 1 ]; then
    for city in ${TRANSPARENTES_DEMO_CITIES:-66001 76001 17001}; do
      python -m app.cli demo seed --city "$city"
    done
    python -m app.cli analytics refresh
  fi
  exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips "*"
'
