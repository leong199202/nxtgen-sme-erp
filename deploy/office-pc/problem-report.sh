#!/usr/bin/env bash
# When the system will not open: collect what an AI assistant (or a helper)
# needs to find the problem, in one block of text.
#
#   sudo /opt/nxtgen-erp/deploy/office-pc/problem-report.sh > report.txt
#
# Copy everything it prints into your AI assistant. Passwords and keys are removed.
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/.env" 2>/dev/null || true
dc() { docker compose --env-file "$HERE/.env" -f "$HERE/compose.yml" "$@"; }
hide() { sed -E 's/(token )[A-Za-z0-9]+:[A-Za-z0-9]+/\1<hidden>/Ig; s/((password|passwd|secret|api_key|api_secret|token)["'"'"']?[[:space:]]*[:=][[:space:]]*["'"'"']?)[^[:space:]"'"'"',}]+/\1<hidden>/Ig; s/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<email>/g'; }

cat <<'TXT'
# Problem report: NxtGen SME ERP (office PC)

I run NxtGen SME ERP (ERPNext v16 + sme_core) on an office PC with Docker.
Source: https://github.com/leong199202/nxtgen-sme-erp. Please read AGENTS.md,
docs/ARCHITECTURE.md and docs/FIXING.md there, then help me fix this. I am not a
programmer: explain each step and tell me before anything that changes data.

## What I was doing when it went wrong
(write it here)
TXT

echo; echo "## PC"
echo '```'
echo "Ubuntu: $(. /etc/os-release; echo "$VERSION")"
echo "Uptime: $(uptime -p)"
df -h / | tail -1 | awk '{print "Disk: "$4" free of "$2" ("$5" used)"}'
free -h | awk '/Mem/{print "Memory: "$7" free of "$2}'
echo "Docker: $(docker --version 2>&1)"
echo '```'

echo; echo "## Containers"
echo '```'
dc ps --format 'table {{.Service}}\t{{.Status}}' 2>&1
echo '```'

echo; echo "## Site health"
echo '```'
dc exec -T backend bash -c "cd /home/frappe/frappe-bench && timeout 60 bench --site ${SITE_NAME:-erp.localhost} sme-problem-report" 2>&1 \
  | sed -n '/^## Health checks/,$p' | hide | head -150
echo '```'

for svc in backend frontend scheduler queue-short db; do
  echo; echo "## Last log lines: $svc"
  echo '```'
  dc logs --no-color --tail 40 "$svc" 2>&1 | hide
  echo '```'
done

echo; echo "## Last backups"
echo '```'
tail -5 /var/log/nxtgen-erp-backup.log 2>/dev/null || echo "No backup log yet"
echo '```'
echo
echo "(Passwords, keys and emails were removed. Read once before sending.)"
