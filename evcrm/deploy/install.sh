#!/usr/bin/env bash
# evcrm one-shot installer for a fresh Ubuntu 22.04 / 24.04 server: DigitalOcean, Google Cloud,
# Oracle Cloud (x86 or ARM/Ampere: every image used is multi-arch).
#
# Run as root on the server:
#   curl -fsSL https://raw.githubusercontent.com/witsanuspb-lab/-Born-tech/claude/vibrant-turing-jg1hs9/evcrm/deploy/install.sh -o install.sh
#   bash install.sh
# or with the answers given up front (no questions asked):
#   EVCRM_DOMAIN=zeekr-pach.borntech.online EVCRM_SHOP_PHONE=02-xxx-xxxx bash install.sh
#
# What it does: timezone Asia/Bangkok, swap (small servers), Docker, firewall 22/80/443,
# downloads the code to /opt/born-tech, writes evcrm/.env (asks for domain + shop phone,
# generates database and admin passwords), starts the site, installs the 08:00 reminder cron.
# Safe to run again: an existing .env is kept, the code is updated, containers rebuilt.
set -euo pipefail

REPO="https://github.com/witsanuspb-lab/-Born-tech.git"
BRANCH="${EVCRM_BRANCH:-claude/vibrant-turing-jg1hs9}"
DIR="/opt/born-tech"
APP="$DIR/evcrm"

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
ask() { local p="$1" d="${2:-}" v; read -r -p "$p${d:+ [$d]}: " v </dev/tty; echo "${v:-$d}"; }

[ "$(id -u)" = 0 ] || { echo "Run as root (sudo -i)"; exit 1; }
. /etc/os-release
[ "${ID:-}" = ubuntu ] || echo "Warning: tested on Ubuntu only (found ${ID:-unknown})"

say "Timezone Asia/Bangkok (the reminder worker runs at 08:00 local time)"
timedatectl set-timezone Asia/Bangkok

if [ "$(free -m | awk '/^Mem:/{print $2}')" -lt 1900 ] && ! swapon --show | grep -q .; then
  say "Adding 2 GB swap (building the website needs more memory than a 1 GB server has)"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

if ! command -v docker >/dev/null; then
  say "Installing Docker"
  apt-get update -qq && apt-get install -y -qq ca-certificates curl git >/dev/null
  curl -fsSL https://get.docker.com | sh >/dev/null
fi
command -v git >/dev/null || apt-get install -y -qq git >/dev/null

if iptables -S INPUT 2>/dev/null | grep -q 'icmp-host-prohibited'; then
  # Oracle Cloud Ubuntu images: iptables (netfilter-persistent) rejects everything but SSH.
  # Do NOT enable ufw on top of it; open 80/443 above the REJECT rule and save.
  say "Firewall (Oracle Cloud style iptables): allow HTTP, HTTPS"
  for port in 80 443; do
    iptables -C INPUT -p tcp --dport "$port" -m state --state NEW -j ACCEPT 2>/dev/null ||
      iptables -I INPUT "$(iptables -L INPUT --line-numbers | awk '/REJECT/{print $1; exit}')" \
        -p tcp --dport "$port" -m state --state NEW -j ACCEPT
  done
  command -v netfilter-persistent >/dev/null && netfilter-persistent save >/dev/null 2>&1 || true
  echo "  Also open TCP 80 and 443 in the cloud console (Oracle: VCN > Security List > Ingress Rules)."
elif command -v ufw >/dev/null; then
  say "Firewall: allow SSH, HTTP, HTTPS"
  ufw allow OpenSSH >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
  ufw --force enable >/dev/null
fi

say "Downloading the code ($BRANCH) to $DIR"
if [ -d "$DIR/.git" ]; then
  git -C "$DIR" fetch -q origin "$BRANCH" && git -C "$DIR" checkout -q "$BRANCH" && git -C "$DIR" reset -q --hard "origin/$BRANCH"
else
  git clone -q --branch "$BRANCH" --depth 1 "$REPO" "$DIR"
fi
cd "$APP"

if [ ! -f .env ]; then
  say "Shop settings (press Enter to skip optional ones)"
  DOMAIN="${EVCRM_DOMAIN:-}"
  [ -n "$DOMAIN" ] || DOMAIN=$(ask "Domain for the website, e.g. zeekr-pach.borntech.online (no https://)")
  DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN%%/*}"; DOMAIN="${DOMAIN#www.}"
  [ -n "$DOMAIN" ] || { echo "A domain is required for HTTPS"; exit 1; }
  SHOP_PHONE="${EVCRM_SHOP_PHONE-}"
  [ -n "${EVCRM_SHOP_PHONE+set}" ] || SHOP_PHONE=$(ask "Shop phone shown on the website (optional)")
  PGPASS=$(openssl rand -hex 24)
  ADMIN_PASS=$(openssl rand -base64 18 | tr -dc 'A-Za-z0-9' | head -c 16)
  say "Hashing the admin password for Caddy"
  HASH=$(docker run --rm caddy:2-alpine caddy hash-password --plaintext "$ADMIN_PASS")

  cp .env.example .env
  set_env() { # key value -> replaces the line KEY=... (value written literally)
    python3 - "$1" "$2" <<'PY'
import re, sys
k, v = sys.argv[1], sys.argv[2]
s = open(".env", encoding="utf-8").read()
s, n = re.subn(rf"^{re.escape(k)}=.*$", lambda m: f"{k}={v}", s, flags=re.M)
if not n:
    s += f"\n{k}={v}\n"
open(".env", "w", encoding="utf-8").write(s)
PY
  }
  set_env APP_ENV production
  set_env DOMAIN "$DOMAIN"
  set_env PUBLIC_BASE_URL "https://$DOMAIN"
  set_env SHOP_PHONE "$SHOP_PHONE"
  set_env POSTGRES_PASSWORD "$PGPASS"
  set_env ADMIN_PASSWORD "$ADMIN_PASS"
  set_env ADMIN_PASSWORD_HASH "'$HASH'"
  set_env EMAIL_PROVIDER ""
  set_env EMAIL_FROM "noreply@$DOMAIN"
  chmod 600 .env
  NEW_ADMIN_PASS="$ADMIN_PASS"
else
  say ".env already exists: keeping it"
  DOMAIN=$(grep -E '^DOMAIN=' .env | cut -d= -f2-)
fi

say "Checking DNS for $DOMAIN and www.$DOMAIN"
SERVER_IP=$(curl -fsS4 --max-time 5 https://ifconfig.me 2>/dev/null || hostname -I | awk '{print $1}')
for name in "$DOMAIN" "www.$DOMAIN"; do
  DNS_IP=$(getent ahostsv4 "$name" | awk 'NR==1{print $1}' || true)
  if [ "$DNS_IP" != "$SERVER_IP" ]; then
    echo "  ! $name points to '${DNS_IP:-nothing}', this server is $SERVER_IP."
    echo "    Add an A record at your domain registrar:  ${name%%$DOMAIN}@ -> $SERVER_IP" | sed 's/www\.@/www/'
  else
    echo "  ok: $name -> $SERVER_IP"
  fi
done
echo "  (the site starts anyway; HTTPS certificates are issued automatically once DNS is right)"

say "Building and starting (first time takes ~5 minutes)"
docker compose up -d --build

say "Daily reminder worker at 08:00 (Asia/Bangkok)"
cat > /etc/cron.d/evcrm-worker <<CRON
# evcrm: send renewal reminders every day at 08:00 server time (Asia/Bangkok)
0 8 * * * root cd $APP && /usr/bin/docker compose run --rm -T api python -m evcrm.worker run >> /var/log/evcrm-worker.log 2>&1
CRON
chmod 644 /etc/cron.d/evcrm-worker

say "Waiting for the API"
for _ in $(seq 1 60); do
  docker compose exec -T api python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')" 2>/dev/null && break
  sleep 3
done
docker compose ps --format 'table {{.Service}}\t{{.State}}'

cat <<DONE

================================================================
 Website : https://$DOMAIN
 Admin   : https://$DOMAIN/admin
DONE
if [ -n "${NEW_ADMIN_PASS:-}" ]; then
cat <<DONE
 Login   : admin / $NEW_ADMIN_PASS
           (write this down now; it is also in $APP/.env)
DONE
fi
cat <<DONE

 Next: add LINE / email keys to $APP/.env, then:
   cd $APP && docker compose up -d
 Update to the latest code later:
   bash $APP/deploy/install.sh
================================================================
DONE
