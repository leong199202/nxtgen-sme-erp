#!/usr/bin/env bash
# Nightly backup: database + attached files, copied to BACKUP_DIR (a USB drive
# folder or local folder) and, if rclone is set up with a remote called
# "erp-backup", to a cloud folder too. Keeps the last 14 days.
#
#   sudo ./deploy/office-pc/backup.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/.env"
KEEP_DAYS=${KEEP_DAYS:-14}
stamp() { date '+%Y-%m-%d %H:%M'; }
dc() { docker compose --env-file "$HERE/.env" -f "$HERE/compose.yml" "$@"; }

echo "[$(stamp)] backup starting"
dc exec -T backend bash -c "cd /home/frappe/frappe-bench && bench --site $SITE_NAME backup --with-files --compress" >/dev/null

target="$BACKUP_DIR/$(date +%Y-%m-%d)"
mkdir -p "$target"
container=$(dc ps -q backend)
docker cp "$container:/home/frappe/frappe-bench/sites/$SITE_NAME/private/backups/." "$target/"
# The site keeps its own copies too; trim those so the PC disk never fills up.
dc exec -T backend bash -c "find /home/frappe/frappe-bench/sites/$SITE_NAME/private/backups -type f -mtime +2 -delete"
find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAYS" -exec rm -rf {} +

if command -v rclone >/dev/null && rclone listremotes 2>/dev/null | grep -qx 'erp-backup:'; then
  rclone copy "$target" "erp-backup:nxtgen-erp/$(date +%Y-%m-%d)" && echo "[$(stamp)] copied to cloud"
fi

size=$(du -sh "$target" | cut -f1)
echo "[$(stamp)] backup done: $target ($size)"
