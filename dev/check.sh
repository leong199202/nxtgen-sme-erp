#!/usr/bin/env bash
# Every check in one command. Run it before you commit (people and AI agents alike).
#
#   ./dev/check.sh          quick checks + the full test suite in the sandbox
#   ./dev/check.sh --quick  quick checks only (no Docker needed)
#
# Each failure says what broke and where to look.
set -uo pipefail
cd "$(dirname "$0")/.."
fails=0
pass() { printf '  \033[32mOK\033[0m   %s\n' "$1"; }
bad()  { printf '  \033[31mFAIL\033[0m %s\n       %s\n' "$1" "$2"; fails=$((fails + 1)); }
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }

step "Python"
if python3 -m compileall -q apps module-template scripts >/dev/null; then pass "all Python files compile"; else bad "Python syntax error" "run: python3 -m compileall apps"; fi
if command -v ruff >/dev/null; then
  if ruff check apps/sme_core -q && ruff format --check apps/sme_core -q; then pass "ruff lint and format"
  else bad "ruff found problems" "run: ruff check --fix apps/sme_core && ruff format apps/sme_core"; fi
else
  echo "  --   ruff not installed (pip install ruff), skipped"
fi

step "Floor app (JavaScript, JSON)"
for f in apps/sme_core/sme_core/public/floor/app.js apps/sme_core/sme_core/public/floor/sw.js; do
  if command -v node >/dev/null; then
    if node --check "$f" 2>/tmp/check-js.txt; then pass "$f"; else bad "$f has a syntax error" "$(head -3 /tmp/check-js.txt)"; fi
  fi
done
while IFS= read -r f; do
  if python3 -c "import json,sys; json.load(open(sys.argv[1], encoding='utf-8'))" "$f" 2>/dev/null; then :; else bad "$f is not valid JSON" "open it and look for a missing comma or quote"; fi
done < <(find apps module-template -name '*.json' -o -name '*.webmanifest')
pass "JSON files parse"

step "Shell scripts"
for f in deploy/office-pc/*.sh dev/*.sh; do
  if bash -n "$f"; then :; else bad "$f has a syntax error" "bash -n $f"; fi
done
pass "shell scripts parse"

if [[ "${1:-}" != "--quick" ]]; then
  step "Tests (sandbox)"
  if ! command -v docker >/dev/null; then
    echo "  --   Docker not installed: tests skipped. Install Docker, then ./dev/sandbox.sh up"
  elif ! docker compose -p sme-sandbox ps --status running 2>/dev/null | grep -q bench; then
    echo "  --   sandbox not running: start it with ./dev/sandbox.sh up, then run this again"
    fails=$((fails + 1))
  else
    out=$(./dev/sandbox.sh test 2>&1)
    if grep -q "FAILED" <<<"$out"; then
      bad "tests failed" "see below"; grep -E "✖|Error|assert" <<<"$out" | head -20
    else
      pass "$(grep -E '^Ran' <<<"$out" | awk '{s+=$2} END {print s" tests"}')"
    fi
  fi
fi

echo
if (( fails )); then printf '\033[31m%s problem(s). Fix them before committing.\033[0m\n' "$fails"; exit 1; fi
printf '\033[32mAll checks passed.\033[0m\n'
