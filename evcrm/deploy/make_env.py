"""Create evcrm/.env for a home/office computer behind Cloudflare Tunnel.

Runs inside a throwaway Python container, so the computer needs only Docker Desktop.
From the evcrm folder:

    Windows (PowerShell):
      docker run --rm -it -v "${PWD}:/app" -w /app python:3.12-slim sh -c "pip install -q bcrypt && python deploy/make_env.py"
    Mac / Linux:
      docker run --rm -it -v "$PWD:/app" -w /app python:3.12-slim sh -c "pip install -q bcrypt && python deploy/make_env.py"

Asks for the domain, shop phone and the Cloudflare Tunnel token; generates the database and
admin passwords and the admin password hash Caddy needs. Never overwrites an existing .env.
"""
from __future__ import annotations

import getpass
import os
import re
import secrets
import string
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # evcrm/


def set_env(text: str, key: str, value: str) -> str:
    line = f"{key}={value}"
    new, n = re.subn(rf"^{re.escape(key)}=.*$", lambda _: line, text, flags=re.M)
    return new if n else new.rstrip("\n") + f"\n{line}\n"


def bcrypt_hash(password: str) -> str:
    import bcrypt  # installed by the docker one-liner
    # Caddy (Go's bcrypt) reads $2a$; the algorithm output is identical to $2b$
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode().replace("$2b$", "$2a$", 1)


def password(n: int) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))


def build_env(template: str, domain: str, phone: str, token: str, admin_pass: str, pg_pass: str,
              hash_fn=bcrypt_hash, shop_name: str | None = None) -> str:
    domain = normalize_domain(domain)
    values = {
        "APP_ENV": "production",
        "DOMAIN": domain,
        "PUBLIC_BASE_URL": f"https://{domain}",
        "SHOP_PHONE": phone.strip(),
        "POSTGRES_PASSWORD": pg_pass,
        "ADMIN_PASSWORD": admin_pass,
        # single quotes: the hash contains $ which docker compose would treat as a variable
        "ADMIN_PASSWORD_HASH": f"'{hash_fn(admin_pass)}'",
        "EMAIL_FROM": f"noreply@{domain}",
        "CLOUDFLARE_TUNNEL_TOKEN": token.strip(),
    }
    if shop_name:
        values["SHOP_NAME"] = values["EMAIL_FROM_NAME"] = shop_name.strip()
    for k, v in values.items():
        template = set_env(template, k, v)
    return template


def normalize_domain(d: str) -> str:
    return re.sub(r"^https?://", "", d.strip().lower()).split("/")[0].removeprefix("www.")


def valid_domain(d: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", normalize_domain(d)))


def valid_phone(p: str) -> bool:
    return bool(re.fullmatch(r"[0-9+\-() ]{0,20}", p.strip()))


def ask(prompt: str, default: str, check, error: str, interactive: bool) -> str:
    """Ask until the answer passes `check` (a pasted command must not become the domain)."""
    if not interactive:
        return default
    while True:
        answer = input(prompt).strip() or default
        if check(answer):
            return answer
        print(error)


def main() -> int:
    env_path = HERE / ".env"
    if env_path.exists():
        print(f".env already exists at {env_path} - not touching it. Delete it first to start over.")
        return 1
    template = (HERE / ".env.example").read_text(encoding="utf-8")
    # Non-interactive use (an assistant or script running it): EVCRM_DOMAIN, EVCRM_SHOP_PHONE,
    # EVCRM_TUNNEL_TOKEN. Anything not given is asked for when a keyboard is attached.
    interactive = sys.stdin.isatty()
    domain = os.environ.get("EVCRM_DOMAIN")
    if domain is None:
        domain = ask("Domain [zeekr-pach.borntech.online]: ", "zeekr-pach.borntech.online", valid_domain,
                     "That is not a domain name (example: zeekr-pach.borntech.online). Press Enter for the default.",
                     interactive)
    elif not valid_domain(domain):
        print(f"EVCRM_DOMAIN is not a domain name: {domain!r}")
        return 1
    phone = os.environ.get("EVCRM_SHOP_PHONE")
    if phone is None:
        phone = ask("Shop phone shown on the website (optional, Enter to skip): ", "", valid_phone,
                    "Only digits, spaces, + - ( ) please, e.g. 02-123-4567. Press Enter to skip.", interactive)
    token = os.environ.get("EVCRM_TUNNEL_TOKEN", "").strip()
    if not token and interactive:
        token = getpass.getpass("Cloudflare Tunnel token (paste, it stays hidden): ").strip()
    # people often paste the whole "cloudflared ... --token eyJ..." / "service install eyJ..." line
    token = token.split()[-1] if token else token
    if not token:
        print("A tunnel token is required (Cloudflare Zero Trust > Networks > Tunnels).")
        return 1
    admin_pass = password(16)
    env_path.write_text(build_env(template, domain, phone, token, admin_pass, password(32),
                                  shop_name=os.environ.get("EVCRM_SHOP_NAME")), encoding="utf-8")
    print(f"\nWrote {env_path}")
    print(f"Admin login:  admin / {admin_pass}   <- write this down now (it is also in .env)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
