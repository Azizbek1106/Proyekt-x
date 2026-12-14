#!/usr/bin/env bash
# Super Trading Robot — one-command setup for a fresh Ubuntu 22.04/24.04 cloud server.
#
#   git clone https://github.com/<you>/super-trading-robot.git
#   cd super-trading-robot && sudo bash infra/install.sh
#
# What it does (and nothing else):
#   1. installs Docker + Compose from Ubuntu's own packages
#   2. adds a swap file on small servers so the build doesn't run out of memory
#   3. creates .env with fresh random secrets (they never leave this server) — DEMO mode stays ON
#   4. picks a free HTTPS address: <your-ip>.sslip.io  (or use your own: DOMAIN=bot.example.com)
#   5. starts the "lite" stack (robot + web + automatic HTTPS) and prints the address for the app
#
# Safe to run again: an existing .env is kept, only missing values are filled in.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT=$(pwd)
COMPOSE=(docker compose -f infra/docker-compose.lite.yml --env-file .env)

say()  { printf '\n\033[1;36m▶ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✔ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✖ %s\033[0m\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run with sudo:  sudo bash infra/install.sh"
[ -f infra/docker-compose.lite.yml ] || die "Run this from the project folder (super-trading-robot)."
. /etc/os-release 2>/dev/null || true
[ "${ID:-}" = "ubuntu" ] || warn "Tested on Ubuntu; continuing on ${PRETTY_NAME:-unknown OS}."

# ── 1. Docker ───────────────────────────────────────────────
if ! docker compose version >/dev/null 2>&1; then
  say "Installing Docker (Ubuntu packages)…"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq docker.io openssl curl ca-certificates >/dev/null
  apt-get install -y -qq docker-compose-v2 >/dev/null 2>&1 \
    || apt-get install -y -qq docker-compose-plugin >/dev/null 2>&1 \
    || die "Could not install Docker Compose v2. Install it, then run this script again."
  systemctl enable --now docker >/dev/null
fi
ok "Docker $(docker --version | awk '{print $3}' | tr -d ,) with $(docker compose version --short)"

# ── 2. Swap on small servers ────────────────────────────────
mem_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$mem_mb" -lt 2500 ] && ! swapon --show | grep -q .; then
  say "Adding a 2 GB swap file (server has ${mem_mb} MB RAM)…"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  ok "Swap enabled"
fi

# ── 3. .env with fresh secrets (never printed) ──────────────
set_env() { # set_env KEY VALUE — replace or append, keep the rest of the file untouched
  if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else printf '%s=%s\n' "$1" "$2" >> .env; fi
}
get_env() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*$//' || true; }

if [ ! -f .env ]; then
  say "Creating .env (DEMO mode, paper broker)…"
  cp .env.example .env
fi
chmod 600 .env
cur_secret=$(get_env SECRET_KEY)
if [ -z "$cur_secret" ] || [ "$cur_secret" = "change-me" ] || [ ${#cur_secret} -lt 32 ]; then
  set_env SECRET_KEY "$(openssl rand -hex 32)"
fi
[ -n "$(get_env POSTGRES_PASSWORD)" ] || set_env POSTGRES_PASSWORD "$(openssl rand -hex 24)"
set_env APP_ENV production

# ── 4. HTTPS address ────────────────────────────────────────
DOMAIN=${DOMAIN:-$(get_env DOMAIN)}
if [ -z "$DOMAIN" ]; then
  ip=$(curl -fsS4 --max-time 8 https://api.ipify.org || curl -fsS4 --max-time 8 https://ifconfig.me || true)
  [[ "$ip" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "Could not detect the public IP. Run again with: sudo DOMAIN=<your-ip>.sslip.io bash infra/install.sh"
  DOMAIN="${ip//./-}.sslip.io"
fi
set_env DOMAIN "$DOMAIN"
set_env CORS_ORIGINS "https://$DOMAIN"
ok "Address: $DOMAIN"

if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null && ok "Firewall: ports 80 and 443 opened"
fi
# Oracle Cloud's Ubuntu images reject everything but SSH with their own iptables rules
if command -v iptables >/dev/null && iptables -S INPUT 2>/dev/null | grep -q -- "-j REJECT"; then
  for port in 80 443; do
    iptables -C INPUT -p tcp --dport "$port" -j ACCEPT 2>/dev/null || iptables -I INPUT 1 -p tcp --dport "$port" -j ACCEPT
  done
  command -v netfilter-persistent >/dev/null && netfilter-persistent save >/dev/null 2>&1
  ok "Firewall (iptables): ports 80 and 443 opened"
fi

# ── 5. Start ────────────────────────────────────────────────
say "Building and starting (first time takes 5–15 minutes on a small server)…"
"${COMPOSE[@]}" up -d --build

say "Waiting for the robot to become healthy…"
for _ in $(seq 1 60); do
  if "${COMPOSE[@]}" exec -T backend python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=3)" >/dev/null 2>&1; then
    ok "Robot is running (DEMO mode)"
    break
  fi
  sleep 5
done

https_ok=no
for _ in $(seq 1 24); do
  if curl -fsS --max-time 5 "https://$DOMAIN/health" >/dev/null 2>&1; then https_ok=yes; break; fi
  sleep 5
done

cat <<EOF

────────────────────────────────────────────────────────────
  Server address for the Android app:   $DOMAIN
  Web version:                          https://$DOMAIN
────────────────────────────────────────────────────────────
EOF
if [ "$https_ok" = yes ]; then
  ok "HTTPS works."
else
  warn "HTTPS is not reachable yet. Open ports 80 and 443 (TCP) in your cloud provider's firewall"
  warn "(security list / security group), wait a minute, then open https://$DOMAIN/health"
fi
cat <<EOF

Next:
  1. In the app (or browser) register — the FIRST account becomes admin.
  2. Then close registration:   sudo bash infra/robotctl.sh lock
  3. Turn on 2FA in Settings.

Everything stays in DEMO mode. Real money is a manual decision: read docs/go-live-checklist.md.
Useful:  sudo bash infra/robotctl.sh status | logs | update | kill | backup
EOF
cd "$ROOT"
