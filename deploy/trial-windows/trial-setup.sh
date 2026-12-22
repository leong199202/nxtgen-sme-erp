#!/usr/bin/env bash
# Runs INSIDE the ERP container (fed in by trial.ps1). Makes the trial site once, then keeps it up to date.
# Usage: bash -s -- <site> <admin-password> <db-root-password> <port>
set -euo pipefail
SITE="$1"; ADMIN_PW="$2"; DB_PW="$3"
cd /home/frappe/frappe-bench
bench set-config -g db_host db
bench set-config -gp db_port 3306
bench set-config -g redis_cache redis://redis-cache:6379
bench set-config -g redis_queue redis://redis-queue:6379
bench set-config -g redis_socketio redis://redis-queue:6379
bench set-config -gp socketio_port 9000
if [ -d "sites/$SITE" ]; then
  echo "Site exists: bringing it up to date"
  bench --site "$SITE" migrate
else
  echo "Creating the trial site (first time: about 5 minutes)"
  bench new-site "$SITE" --mariadb-user-host-login-scope='172.%.%.%' \
    --db-root-password "$DB_PW" --admin-password "$ADMIN_PW" \
    --install-app erpnext --install-app sme_core --set-default
  for a in $(sed -n '/^sme_core$/,$p' sites/apps.txt | tail -n +2); do
    bench --site "$SITE" list-apps | grep -q "^$a" || bench --site "$SITE" install-app "$a"
  done
  bench --site "$SITE" enable-scheduler
  # The desk page checks where it is opened from; the trial is opened as localhost:<port>.
  bench --site "$SITE" set-config host_name "http://localhost:${4:-8080}"
  echo "Loading made-up demo data"
  bench --site "$SITE" execute sme_core.demo.load
fi
