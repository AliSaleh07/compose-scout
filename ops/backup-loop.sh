#!/bin/sh
# One backup at start, then daily. Written to a temporary name first, so a partial file never looks finished.
set -u
one() {
  t=$(date -u +%Y%m%d-%H%M%S)
  while [ -e "/backups/db-$t.dump" ]; do sleep 1; t=$(date -u +%Y%m%d-%H%M%S); done  # never replace a finished backup
  if pg_dump -Fc -f "/backups/.db-$t.tmp" && pg_restore -l "/backups/.db-$t.tmp" >/dev/null && tar -C /assets -czf "/backups/.assets-$t.tmp" .; then
    mv "/backups/.assets-$t.tmp" "/backups/assets-$t.tar.gz" && mv "/backups/.db-$t.tmp" "/backups/db-$t.dump"
    echo "{\"msg\":\"backup ok\",\"file\":\"db-$t.dump\"}"
    find /backups -maxdepth 1 \( -name 'db-*.dump' -o -name 'assets-*.tar.gz' \) -mtime "+${KEEP_DAYS:-14}" -delete
  else
    rm -f /backups/.*.tmp; echo '{"level":"ERROR","msg":"backup failed"}' >&2; return 1
  fi
}
umask 077
[ "${1:-}" = once ] && { one; exit $?; }
trap 'exit 0' TERM INT
while :; do one; sleep 86400 & wait $!; done
