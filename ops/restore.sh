#!/usr/bin/env bash
# ops/restore.sh backups/db-YYYYMMDD-HHMMSS.dump : replaces the current database and images with that backup.
set -euo pipefail
cd "$(dirname "$0")/.."
dump=${1:?usage: ops/restore.sh backups/db-YYYYMMDD-HHMMSS.dump}
[ -f "$dump" ] || { echo "no such file: $dump" >&2; exit 1; }
assets="$(dirname "$dump")/$(basename "$dump" .dump | sed 's/^db-/assets-/').tar.gz"
if [ "${2:-}" != --yes ]; then
  read -rp "This replaces all current data with $(basename "$dump"). Type restore to continue: " a; [ "$a" = restore ] || exit 1
fi
echo "Saving the current state first..."
docker compose exec -T backup sh /backup-loop.sh once
docker compose stop api
# --single-transaction: either the whole backup lands or nothing changes
docker compose exec -T db pg_restore -U academy -d academy --clean --if-exists --no-owner --single-transaction < "$dump"
docker compose up -d --wait api
if [ -f "$assets" ]; then docker compose exec -T api tar -C /data/assets --no-same-owner --no-same-permissions --no-overwrite-dir -xzf - < "$assets"; fi
echo "Restored $(basename "$dump")"
