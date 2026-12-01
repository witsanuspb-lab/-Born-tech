#!/bin/sh
# evcrm database backups. Runs in the `backup` container (postgres:16-alpine, busybox sh).
#
#   sh /backup.sh daemon          # stay running: back up daily at BACKUP_AT (default 02:30),
#                                 # or as soon as the computer is on if that time was missed
#   sh /backup.sh now             # one backup right now
#   sh /backup.sh list            # backups on disk, newest first
#   sh /backup.sh restore FILE --yes   # REPLACE the database with FILE (makes a safety backup first)
#
# Connection comes from PGHOST / PGUSER / PGPASSWORD / PGDATABASE.
# Files: <BACKUP_PATH>/evcrm-YYYYmmdd-HHMMSS.dump (pg_dump custom format, checked with pg_restore --list).
# Dumps hold customers' personal data: keep the folder private (see README).
set -eu

DIR=${BACKUP_PATH:-/backups}
KEEP_DAYS=${BACKUP_KEEP_DAYS:-14}
AT=${BACKUP_AT:-02:30}
PREFIX=evcrm

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') backup: $*"; }

backup_now() {
  mkdir -p "$DIR"
  base="$DIR/$PREFIX-$(date +%Y%m%d-%H%M%S)"
  f="$base.dump"
  n=1
  while [ -e "$f" ] || [ -e "$f.partial" ]; do f="$base-$n.dump"; n=$((n + 1)); done  # never overwrite a backup
  tmp="$f.partial"
  # write to .partial, verify it reads back, then rename: a half-written file is never kept as a backup
  if pg_dump --format=custom --no-owner --no-privileges --file="$tmp" && pg_restore --list "$tmp" >/dev/null; then
    mv "$tmp" "$f"
    log "ok $(basename "$f") ($(du -k "$f" | cut -f1) KB)"
  else
    rm -f "$tmp"
    log "FAILED: database not reachable or dump unreadable"
    return 1
  fi
  [ "${NO_PRUNE:-}" = 1 ] && return 0   # restore: the file being restored may be older than KEEP_DAYS
  # retention: delete dumps older than KEEP_DAYS days, but never the newest one
  newest=$(ls -1t "$DIR"/$PREFIX-*.dump 2>/dev/null | head -n 1)
  find "$DIR" -maxdepth 1 -name "$PREFIX-*.dump" -mtime +"$KEEP_DAYS" | while read -r old; do
    [ "$old" = "$newest" ] && continue
    rm -f "$old" && log "removed old backup $(basename "$old")"
  done
  find "$DIR" -maxdepth 1 -name "$PREFIX-*.dump.partial" -mmin +60 -exec rm -f {} \; 2>/dev/null || true
}

has_backup_today() {
  ls "$DIR"/$PREFIX-"$(date +%Y%m%d)"-*.dump >/dev/null 2>&1
}

after_backup_time() {  # true once the clock has passed BACKUP_AT today (HH:MM compared as text)
  awk -v now="$(date +%H:%M)" -v at="$AT" 'BEGIN { exit !(now >= at) }'
}

case "${1:-}" in
  daemon)
    log "started: daily at $AT, keep $KEEP_DAYS days, folder $DIR"
    until pg_isready -q; do sleep 3; done
    while :; do
      if after_backup_time && ! has_backup_today; then
        backup_now || true   # retried on the next loop pass (every 5 min) until it works
      fi
      sleep 300
    done
    ;;
  now)
    backup_now
    ;;
  list)
    ls -1t "$DIR"/$PREFIX-*.dump 2>/dev/null || echo "no backups yet in $DIR"
    ;;
  restore)
    file=${2:-}
    case "$file" in /*) ;; ?*) file="$DIR/$file" ;; esac
    [ -n "${2:-}" ] && [ -f "$file" ] || { echo "usage: restore FILE --yes   (FILE from: sh /backup.sh list)"; exit 2; }
    if [ "${3:-}" != "--yes" ]; then
      echo "This REPLACES everything in database '$PGDATABASE' with $(basename "$file")."
      echo "Stop the api and worker first, then run again with --yes at the end."
      exit 2
    fi
    log "safety backup of the current data before restoring"
    NO_PRUNE=1 backup_now
    [ -f "$file" ] || { log "restore file disappeared, nothing changed"; exit 1; }
    pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction --dbname="$PGDATABASE" "$file"
    log "restored $(basename "$file")"
    ;;
  *)
    echo "usage: sh /backup.sh daemon|now|list|restore FILE --yes"
    exit 2
    ;;
esac
