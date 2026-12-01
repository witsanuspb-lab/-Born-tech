#!/usr/bin/env bash
# zeekr-pach / evcrm: set up (or update) the website on this Mac (or a Linux desktop).
# Needs: Docker Desktop running. Cloudflare Tunnel token ready (Zero Trust > Networks > Tunnels).
#
# Open Terminal and paste:
#   curl -fsSL https://raw.githubusercontent.com/witsanuspb-lab/-Born-tech/claude/vibrant-turing-jg1hs9/evcrm/deploy/setup-mac.sh -o setup-mac.sh && bash setup-mac.sh
#
# Installs to ~/zeekr-pach/evcrm (not Documents: iCloud would sync the passwords).
# Run it again to update; the existing .env and the database are kept.
set -euo pipefail

BRANCH="claude/vibrant-turing-jg1hs9"
ZIP_URL="https://github.com/witsanuspb-lab/-Born-tech/archive/refs/heads/$BRANCH.zip"
TARGET="$HOME/zeekr-pach"
APP="$TARGET/evcrm"
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.tunnel.yml)
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

step "Checking Docker Desktop"
if ! docker info >/dev/null 2>&1; then
  echo "Docker Desktop is not running. Open it, wait for 'Engine running', then run this again."
  exit 1
fi

step "Downloading the code"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
curl -fsSL "$ZIP_URL" -o "$TMP/src.zip"
unzip -q "$TMP/src.zip" -d "$TMP/src"
SRC=$(find "$TMP/src" -mindepth 1 -maxdepth 1 -type d | head -1)
cd "$HOME"   # never stand inside the folder being replaced
if [ -f "$APP/.env" ]; then
  cp "$APP/.env" "$TMP/env.backup"
  step "Stopping the running website for the update (data is kept)"
  (cd "$APP" && "${COMPOSE[@]}" down)
fi
mkdir -p "$TARGET"
rm -rf "$APP"
cp -R "$SRC/evcrm" "$APP"
[ -f "$TMP/env.backup" ] && cp "$TMP/env.backup" "$APP/.env"
cd "$APP"
echo "Code is in $APP"

if [ ! -f .env ]; then
  step "Creating the settings file (.env)"
  echo "It asks for the domain (press Enter for zeekr-pach.borntech.online), the shop phone, and the Cloudflare Tunnel token."
  docker run --rm -it -v "$APP:/app" -w /app python:3.12-slim \
    sh -c "pip install -q --root-user-action=ignore bcrypt && python deploy/make_env.py" </dev/tty
  [ -f .env ] || { echo "No .env was created. Run again when the tunnel token is ready."; exit 1; }
fi

step "Building and starting the website (first time: 5-10 minutes)"
"${COMPOSE[@]}" up -d --build

step "Waiting for the system to be ready"
ready=no
for _ in $(seq 1 60); do
  if "${COMPOSE[@]}" exec -T api python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')" >/dev/null 2>&1; then
    ready=yes; break
  fi
  sleep 3
done
"${COMPOSE[@]}" ps

DOMAIN=$(grep -E '^DOMAIN=' .env | cut -d= -f2- || true)
echo
echo "================================================================"
[ "$ready" = yes ] && echo " The website is running." || echo " Still starting; check again in a minute."
echo " Website : https://$DOMAIN"
echo " Admin   : https://$DOMAIN/admin   (user: admin, password: ADMIN_PASSWORD in $APP/.env)"
echo " Keep this Mac awake and Docker Desktop running. Update later: run the same command again."
echo "================================================================"
command -v open >/dev/null && open "https://$DOMAIN" || true
