#!/usr/bin/env bash
# Apply sync-stores-to-prod.py's SQL to the beta VM, behind a fresh dump.
#
# The SQL is one transaction, so a failure anywhere leaves prod exactly as it
# was. The dump is for the case the statements all succeed and the result is
# still wrong.
set -euo pipefail

HOST=rafeeqy-vm.me-central1-a.rafeeqy-beta-2026
HERE="$(cd "$(dirname "$0")" && pwd)"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)

echo "── generating from the local database ──"
SQL=$(python3 "$HERE/sync-stores-to-prod.py")

echo "── backing prod up first ──"
ssh -o ConnectTimeout=20 "$HOST" "mkdir -p ~/backups && \
  docker exec rafeeqy-postgres pg_dump -U trynbuy -d rafeeqy \
    -t app.config_store -t app.store_document \
  | gzip > ~/backups/stores-pre-sync-$STAMP.sql.gz && \
  gzip -t ~/backups/stores-pre-sync-$STAMP.sql.gz && \
  ls -la ~/backups/stores-pre-sync-$STAMP.sql.gz"

echo "── applying ──"
printf '%s\n' "$SQL" | ssh -o ConnectTimeout=20 "$HOST" \
  "docker exec -i rafeeqy-postgres psql -U trynbuy -d rafeeqy -v ON_ERROR_STOP=1" \
  | grep -vE '^(INSERT|UPDATE|BEGIN|COMMIT) ' || true

echo "── restarting rafeeqy-service (theme cache is in-process) ──"
ssh -o ConnectTimeout=20 "$HOST" "docker restart rafeeqy-service" >/dev/null
for i in $(seq 1 30); do
  h=$(ssh -o ConnectTimeout=20 "$HOST" \
       "docker inspect -f '{{.State.Health.Status}}' rafeeqy-service" 2>/dev/null || echo unknown)
  [ "$h" = healthy ] && { echo "  healthy"; break; }
  sleep 10
done

echo "── what the storefront now publishes ──"
curl -s https://askrafeeky.com/api/store-hub/stores \
  | python3 -c 'import sys,json;print([s["code"] for s in json.load(sys.stdin)])'
