#!/usr/bin/env bash
# Throwaway ERPNext + sme_core site for development and tests. See compose.yml.
set -euo pipefail
cd "$(dirname "$0")"
SITE=sandbox.localhost
dc() { docker compose -f compose.yml ${SANDBOX_EXTRA_COMPOSE:+-f "$SANDBOX_EXTRA_COMPOSE"} "$@"; }
in_bench() { dc exec -T -u frappe bench bash -lc "cd /home/frappe/frappe-bench && $*"; }

case "${1:-}" in
  up)
    dc up -d
    in_bench "bench set-config -g db_host db && bench set-config -g redis_cache redis://redis:6379 \
      && bench set-config -g redis_queue redis://redis:6379 && bench set-config -g redis_socketio redis://redis:6379"
    # sme_core has no Python dependencies of its own, so a .pth path is enough (works offline).
    in_bench "echo /home/frappe/frappe-bench/apps/sme_core > \$(./env/bin/python -c 'import site;print(site.getsitepackages()[0])')/sme_core.pth \
      && (grep -qx sme_core sites/apps.txt || { echo; echo sme_core; } >> sites/apps.txt) && sed -i '/^\$/d' sites/apps.txt"
    if ! in_bench "test -d sites/$SITE"; then
      in_bench "bench new-site $SITE --db-root-password sandbox-root --admin-password admin \
        --mariadb-user-host-login-scope='%' --install-app erpnext --install-app sme_core"
    else
      in_bench "bench --site $SITE migrate"
    fi
    in_bench "bench --site $SITE set-config allow_tests true && bench --site $SITE set-config developer_mode 1 \
      && ln -sfn /home/frappe/frappe-bench/apps/sme_core/sme_core/public sites/assets/sme_core"
    echo "Sandbox ready. Start the web server with: ./dev/sandbox.sh serve  (then open http://127.0.0.1:8000/floor)"
    ;;
  serve)
    in_bench "bench use $SITE && bench serve --port 8000 --noreload" ;;
  test)
    shift || true
    in_bench "bench --site $SITE run-tests --app sme_core $*" ;;
  shell)
    dc exec -u frappe bench bash ;;
  down)
    dc down -v ;;
  *)
    echo "Usage: $0 up | serve | test [--module ...] | shell | down"; exit 1 ;;
esac
