#!/usr/bin/env bash
# NxtGen SME ERP: set up the office PC in one go.
#
#   sudo ./deploy/office-pc/install.sh
#
# It asks three plain questions, then installs Docker (if needed), builds the
# system, creates the company database, and turns on nightly backups.
# Running it again is safe: it keeps what is already there.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
ENV_FILE="$HERE/.env"
SECRETS="$HERE/PASSWORDS.txt"

say()  { printf '\n\033[1m%s\033[0m\n' "$*"; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
fail() { printf '\n\033[31mStopped: %s\033[0m\n' "$*" >&2; exit 1; }
ask()  { local prompt="$1" default="${2:-}" reply; read -r -p "  $prompt${default:+ [$default]}: " reply; echo "${reply:-$default}"; }
secret() { head -c 512 /dev/urandom | tr -dc 'A-Za-z0-9' | cut -c1-"${1:-24}"; }

[[ $EUID -eq 0 ]] || fail "Run it with sudo: sudo $0"
grep -qiE 'ubuntu|debian' /etc/os-release || fail "This installer is for Ubuntu (24.04 recommended)."

cpus=$(nproc); mem_gb=$(( $(awk '/MemTotal/{print $2}' /proc/meminfo) / 1024 / 1024 ))
disk_gb=$(df -BG --output=avail / | tail -1 | tr -dc 0-9)
say "Checking this PC"
ok "$cpus processor cores, ${mem_gb} GB memory, ${disk_gb} GB free disk"
(( cpus >= 4 )) || echo "  ! 4 cores or more is recommended."
(( mem_gb >= 7 )) || echo "  ! 8 GB memory or more is recommended."
(( disk_gb >= 40 )) || fail "Needs at least 40 GB of free disk."

# ---------------------------------------------------------------- questions
if [[ -f "$ENV_FILE" ]]; then
  say "Found an earlier setup; keeping its answers."
  # shellcheck disable=SC1090
  source "$ENV_FILE"
else
  say "Three questions (press Enter to accept the answer in [brackets])"
  COMPANY_NAME=$(ask "Business name, as on your invoices" "")
  [[ -n "$COMPANY_NAME" ]] || fail "The business name is needed."
  BACKUP_DIR=$(ask "Where should nightly backups go? A USB drive folder, or Enter for this PC only" "/var/backups/nxtgen-erp")
  TUNNEL_TOKEN=$(ask "Cloudflare tunnel token for the member app and Delivery Planner (Enter to skip, add later)" "")
  SITE_NAME="erp.localhost"
  DB_ROOT_PASSWORD=$(secret 32)
  ADMIN_PASSWORD=$(secret 16)
  umask 077
  cat > "$ENV_FILE" <<EOF
# Written by install.sh. Keep this file private.
COMPANY_NAME="$COMPANY_NAME"
SITE_NAME=$SITE_NAME
BACKUP_DIR="$BACKUP_DIR"
TUNNEL_TOKEN=$TUNNEL_TOKEN
DB_ROOT_PASSWORD=$DB_ROOT_PASSWORD
ADMIN_PASSWORD=$ADMIN_PASSWORD
HTTP_PORT=80
ERP_IMAGE=nxtgen-erp:local
EOF
  cat > "$SECRETS" <<EOF
NxtGen SME ERP - keep this paper safe.

Sign in at: http://$(hostname -I | awk '{print $1}')/
User: Administrator
Password: $ADMIN_PASSWORD

Change this password after the first sign-in (top right > My Settings).
EOF
  umask 022
fi

# ---------------------------------------------------------------- docker
say "Installing Docker (skipped if it is already there)"
if ! command -v docker >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq ca-certificates curl >/dev/null
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${UBUNTU_CODENAME:-$VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin >/dev/null
fi
systemctl enable --now docker >/dev/null 2>&1 || true
ok "Docker $(docker --version | awk '{print $3}' | tr -d ,)"

dc() { docker compose --env-file "$ENV_FILE" -f "$HERE/compose.yml" "$@"; }
in_backend() { dc exec -T backend bash -c "cd /home/frappe/frappe-bench && $*"; }

# ---------------------------------------------------------------- build and start
say "Building the system (first time: about 5 to 15 minutes)"
docker build -q -f "$HERE/Containerfile" -t nxtgen-erp:local "$REPO" >/dev/null
ok "Built"

profiles=()
[[ -n "${TUNNEL_TOKEN:-}" ]] && profiles=(--profile tunnel)
dc "${profiles[@]}" up -d --remove-orphans >/dev/null 2>&1
ok "Started"

say "Creating the company database (first time: about 5 minutes)"
in_backend "bench set-config -g db_host db && bench set-config -gp db_port 3306 \
  && bench set-config -g redis_cache redis://redis-cache:6379 \
  && bench set-config -g redis_queue redis://redis-queue:6379 \
  && bench set-config -g redis_socketio redis://redis-queue:6379 \
  && bench set-config -gp socketio_port 9000" >/dev/null
if in_backend "test -d sites/$SITE_NAME"; then
  in_backend "bench --site $SITE_NAME migrate" >/dev/null
  ok "Already there; brought up to date"
else
  in_backend "bench new-site $SITE_NAME --mariadb-user-host-login-scope='172.%.%.%' \
    --db-root-password '$DB_ROOT_PASSWORD' --admin-password '$ADMIN_PASSWORD' \
    --install-app erpnext --install-app sme_core --set-default" >/dev/null
  ok "Created"
fi
# Modules (every app after sme_core in apps.txt) are installed if the site lacks them.
in_backend 'for a in $(sed -n "/^sme_core$/,\$p" sites/apps.txt | tail -n +2); do \
  bench --site '"$SITE_NAME"' list-apps | grep -q "^$a" || bench --site '"$SITE_NAME"' install-app "$a"; done' >/dev/null
in_backend "bench --site $SITE_NAME enable-scheduler && bench --site $SITE_NAME set-config server_script_enabled 0" >/dev/null
dc restart frontend >/dev/null 2>&1

# ---------------------------------------------------------------- backups
say "Turning on nightly backups (1 am)"
mkdir -p "$BACKUP_DIR"
cat > /etc/cron.d/nxtgen-erp-backup <<EOF
# NxtGen SME ERP nightly backup. Log: /var/log/nxtgen-erp-backup.log
0 1 * * * root $HERE/backup.sh >> /var/log/nxtgen-erp-backup.log 2>&1
EOF
ok "Backups go to $BACKUP_DIR"

ip=$(hostname -I | awk '{print $1}')
say "Done."
cat <<EOF

  On any computer in the office, open:   http://$ip/
  Floor phones (same Wi-Fi), open:       http://$ip/floor

  The Administrator password is in:      $SECRETS
  Print it or write it down, then delete that file.

  Next: sign in, finish the short ERPNext setup (company "$COMPANY_NAME",
  Malaysia, MYR), then open "SME Settings" to add racks and bring in
  customers and items from AutoCount.
EOF
