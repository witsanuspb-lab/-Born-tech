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
mkdir -p "$APP"
find "$APP" -mindepth 1 -maxdepth 1 -exec rm -rf {} +   # empty the folder; keep the folder itself
cp -R "$SRC/evcrm/." "$APP/"
[ -f "$TMP/env.backup" ] && cp "$TMP/env.backup" "$APP/.env"
cd "$APP"
echo "Code is in $APP"

if [ ! -f .env ]; then
  step "Creating the settings file (.env)"
  echo "It asks for the domain (press Enter for zeekr-pach.borntech.online), the shop phone, and the Cloudflare Tunnel token."
  CMD="pip install -q --root-user-action=ignore bcrypt && python deploy/make_env.py"
  if [ -n "${EVCRM_TUNNEL_TOKEN:-}" ]; then   # non-interactive: answers from EVCRM_* variables
    docker run --rm -e EVCRM_TUNNEL_TOKEN -e EVCRM_DOMAIN -e EVCRM_SHOP_PHONE -e EVCRM_SHOP_NAME -v "$APP:/app" -w /app python:3.12-slim sh -c "$CMD"
  else
    docker run --rm -it -v "$APP:/app" -w /app python:3.12-slim sh -c "$CMD" </dev/tty
  fi
  [ -f .env ] || { echo "No .env was created. Run again when the tunnel token is ready."; exit 1; }
fi

# a cloudflared started by hand for the same tunnel would split the traffic (half the requests 502)
ours=$(docker ps -q --filter "ancestor=cloudflare/cloudflared:latest" --filter "label=com.docker.compose.project=evcrm" || true)
for c in $(docker ps -q --filter "ancestor=cloudflare/cloudflared:latest" || true); do
  case " $ours " in *" $c "*) ;; *) step "Stopping a cloudflared container started by hand ($c)"; docker stop "$c" >/dev/null ;; esac
done

# installs made before the rename still carry the old default name in .env
if [ -z "${EVCRM_SHOP_NAME:-}" ] && [ -f .env ] && grep -qE '^SHOP_NAME=BORN TECH EV[[:space:]]*$' .env; then
  EVCRM_SHOP_NAME="ZEEKR SRINAKARIN BY PACH"
fi
if [ -n "${EVCRM_SHOP_NAME:-}" ] && [ -f .env ]; then
  step "Shop name: $EVCRM_SHOP_NAME"
  python3 - "$EVCRM_SHOP_NAME" <<'PY'
import re, sys
name = sys.argv[1]
s = open(".env", encoding="utf-8").read()
s = re.sub(r"^(SHOP_NAME|EMAIL_FROM_NAME)=.*$", lambda m: f"{m.group(1)}={name}", s, flags=re.M)
open(".env", "w", encoding="utf-8").write(s)
PY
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
echo " Backups : $TARGET/backups  (every night 02:30, kept 14 days; copy them to another disk too)"
echo " Keep this Mac awake and Docker Desktop running. Update later: run the same command again."
echo "================================================================"
command -v open >/dev/null && open "https://$DOMAIN" || true
