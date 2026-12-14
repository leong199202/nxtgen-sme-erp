#!/usr/bin/env bash
# Put a backup back. Lists the days you can choose from.
#
#   sudo ./deploy/office-pc/restore.sh            pick from a list
#   sudo ./deploy/office-pc/restore.sh 2026-12-13 a given day
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/.env"
dc() { docker compose --env-file "$HERE/.env" -f "$HERE/compose.yml" "$@"; }

day="${1:-}"
if [[ -z "$day" ]]; then
  echo "Backups found:"
  ls -1 "$BACKUP_DIR" | sort -r | head -14 | nl
  read -r -p "Type the number of the day to put back: " n
  day=$(ls -1 "$BACKUP_DIR" | sort -r | sed -n "${n}p")
fi
dir="$BACKUP_DIR/$day"
[[ -d "$dir" ]] || { echo "No backup for $day"; exit 1; }

db=$(ls -1t "$dir"/*-database.sql.gz | head -1)
pub=$(ls -1t "$dir"/*-files.t* 2>/dev/null | grep -v private | head -1 || true)
priv=$(ls -1t "$dir"/*-private-files.t* 2>/dev/null | head -1 || true)

echo "This replaces ALL current data with the backup from $day."
read -r -p "Type YES to continue: " sure
[[ "$sure" == "YES" ]] || { echo "Nothing changed."; exit 0; }

echo "Saving today's data first, just in case..."
"$HERE/backup.sh" >/dev/null

container=$(dc ps -q backend)
docker cp "$db" "$container:/tmp/restore-db.sql.gz"
args="/tmp/restore-db.sql.gz"
if [[ -n "$pub" ]]; then docker cp "$pub" "$container:/tmp/$(basename "$pub")"; args="$args --with-public-files /tmp/$(basename "$pub")"; fi
if [[ -n "$priv" ]]; then docker cp "$priv" "$container:/tmp/$(basename "$priv")"; args="$args --with-private-files /tmp/$(basename "$priv")"; fi
dc exec -T backend bash -c "cd /home/frappe/frappe-bench && bench --site $SITE_NAME restore $args --db-root-password '$DB_ROOT_PASSWORD' && bench --site $SITE_NAME migrate"
dc restart >/dev/null 2>&1
echo "Restored the backup from $day."
