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
    # Link every app in ../apps (sme_core first, then each module). They have no Python
    # dependencies of their own, so a .pth path is enough (works offline).
    in_bench 'SP=$(./env/bin/python -c "import site;print(site.getsitepackages()[0])"); \
      for name in $(ls /home/frappe/sme-apps); do \
        [ -f /home/frappe/sme-apps/$name/pyproject.toml ] || continue; \
        ln -sfn /home/frappe/sme-apps/$name apps/$name; \
        echo /home/frappe/frappe-bench/apps/$name > $SP/$name.pth; \
        ln -sfn /home/frappe/frappe-bench/apps/$name/$name/public sites/assets/$name; \
      done; \
      L=$(grep -v "^$" sites/apps.txt); printf "%s\\n" "$L" > sites/apps.txt; grep -qx sme_core sites/apps.txt || echo sme_core >> sites/apps.txt; \
      for name in $(ls /home/frappe/sme-apps); do \
        [ -f /home/frappe/sme-apps/$name/pyproject.toml ] && [ $name != sme_core ] || continue; \
        grep -qx $name sites/apps.txt || echo $name >> sites/apps.txt; \
      done'
    MODULES=$(cd ../apps && for d in */; do d=${d%/}; if [ "$d" != sme_core ] && [ -f "$d/pyproject.toml" ]; then echo "$d"; fi; done)
    if ! in_bench "test -d sites/$SITE"; then
      in_bench "bench new-site $SITE --db-root-password sandbox-root --admin-password admin \
        --mariadb-user-host-login-scope='%' --install-app erpnext --install-app sme_core"
    else
      in_bench "bench --site $SITE migrate"
    fi
    for m in $MODULES; do
      in_bench "bench --site $SITE list-apps | grep -q '^$m' || bench --site $SITE install-app $m"
    done
    in_bench "bench --site $SITE set-config allow_tests true && bench --site $SITE set-config developer_mode 1"
    echo "Sandbox ready. Start the web server with: ./dev/sandbox.sh serve  (then open http://127.0.0.1:8000/floor)"
    ;;
  serve)
    in_bench "bench use $SITE && bench serve --port 8000 --noreload" ;;
  test)
    shift || true
    # ./dev/sandbox.sh test                 all apps
    # ./dev/sandbox.sh test --app sme_core  one app (any other run-tests options work too)
    if [[ " $* " == *" --app "* ]]; then in_bench "bench --site $SITE run-tests $*"; else
      for a in $(cd ../apps && ls -d */ | tr -d /); do
        if [ -f "../apps/$a/pyproject.toml" ]; then in_bench "bench --site $SITE run-tests --app $a $*"; fi
      done
    fi ;;
  shell)
    dc exec -u frappe bench bash ;;
  down)
    dc down -v ;;
  *)
    echo "Usage: $0 up | serve | test [--module ...] | shell | down"; exit 1 ;;
esac
