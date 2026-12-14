#!/usr/bin/env bash
# Update to the latest version: backs up first, then rebuilds and restarts.
#
#   sudo ./deploy/office-pc/update.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
# shellcheck disable=SC1091
source "$HERE/.env"
dc() { docker compose --env-file "$HERE/.env" -f "$HERE/compose.yml" "$@"; }

echo "1/4 Backing up first..."
"$HERE/backup.sh"

echo "2/4 Getting the new version..."
git -C "$REPO" pull --ff-only

echo "3/4 Rebuilding..."
docker tag nxtgen-erp:local nxtgen-erp:previous 2>/dev/null || true
docker build -q -f "$HERE/Containerfile" -t nxtgen-erp:local "$REPO" >/dev/null
profiles=(); [[ -n "${TUNNEL_TOKEN:-}" ]] && profiles=(--profile tunnel)
dc "${profiles[@]}" up -d --remove-orphans >/dev/null 2>&1

echo "4/4 Updating the database..."
if ! dc exec -T backend bash -c "cd /home/frappe/frappe-bench && bench --site $SITE_NAME migrate" >/dev/null; then
  echo "The update did not finish. Going back to the previous version."
  docker tag nxtgen-erp:previous nxtgen-erp:local
  dc "${profiles[@]}" up -d >/dev/null
  echo "Back on the previous version. Last night's and today's backups are in $BACKUP_DIR."
  exit 1
fi
# A module added since the last update gets installed now.
dc exec -T backend bash -c 'cd /home/frappe/frappe-bench && for a in $(sed -n "/^sme_core$/,\$p" sites/apps.txt | tail -n +2); do \
  bench --site '"$SITE_NAME"' list-apps | grep -q "^$a" || bench --site '"$SITE_NAME"' install-app "$a"; done' >/dev/null
echo "Updated."
