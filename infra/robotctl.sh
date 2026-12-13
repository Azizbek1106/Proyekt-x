#!/usr/bin/env bash
# Everyday commands for a server set up with infra/install.sh (lite stack).
#   sudo bash infra/robotctl.sh <command>
set -euo pipefail
cd "$(dirname "$0")/.."
C=(docker compose -f infra/docker-compose.lite.yml --env-file .env)
[ -f .env ] || { echo "No .env — run: sudo bash infra/install.sh" >&2; exit 1; }

set_env() { if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else printf '%s=%s\n' "$1" "$2" >> .env; fi; }

case "${1:-help}" in
  status)  "${C[@]}" ps; echo; "${C[@]}" exec -T backend python -c \
             "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=5).read().decode())" ;;
  logs)    "${C[@]}" logs --tail=200 -f backend ;;
  restart) "${C[@]}" restart backend ;;
  update)  "$0" backup; git pull --ff-only && "${C[@]}" up -d --build ;;
  kill)    # EMERGENCY STOP: closes robot positions and latches until re-armed in the app
           "${C[@]}" exec -T backend sh -c 'echo "{\"by\":\"robotctl\"}" > /data/KILL_SWITCH' && echo "Kill switch engaged." ;;
  lock)    set_env ALLOW_REGISTRATION false; "${C[@]}" up -d backend; echo "Registration closed." ;;
  unlock)  set_env ALLOW_REGISTRATION true; "${C[@]}" up -d backend; echo "Registration open — lock it again after use." ;;
  backup)  mkdir -p backups
           # consistent online snapshot (sqlite backup API) → copy out → remove the temporary file
           "${C[@]}" exec -T backend python -c \
             "import sqlite3;s=sqlite3.connect('/data/robot.db');d=sqlite3.connect('/data/.backup.db');s.backup(d);d.close()"
           "${C[@]}" cp backend:/data/.backup.db "backups/robot-$(date +%F-%H%M).db"
           "${C[@]}" exec -T backend rm -f /data/.backup.db
           ls -1t backups | tail -n +15 | sed 's|^|backups/|' | xargs -r rm --
           echo "Saved to backups/ (last 14 kept)." ;;
  address) grep -E '^DOMAIN=' .env | cut -d= -f2 ;;
  *) cat <<'USAGE'
Usage: sudo bash infra/robotctl.sh <command>
  status    containers + health        logs      follow robot logs
  restart   restart the robot          update    backup, git pull, rebuild
  kill      EMERGENCY stop (kill switch)
  lock      close registration         unlock    reopen registration
  backup    copy the database to backups/
  address   print the address to enter in the app
USAGE
     ;;
esac
