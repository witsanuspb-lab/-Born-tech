"""deploy/make_env.py writes a .env that docker compose and Caddy can use."""
import importlib.util
from pathlib import Path

import pytest

bcrypt = pytest.importorskip("bcrypt")  # only make_env.py uses it, not the backend

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("make_env", ROOT / "deploy" / "make_env.py")
make_env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_env)


def test_build_env_from_example():
    tpl = (ROOT / ".env.example").read_text(encoding="utf-8")
    out = make_env.build_env(tpl, "https://www.zeekr-pach.borntech.online/", "02-111-2222", " tok123 \n",
                             "AdminPass123", "pg-secret")
    env = dict(line.split("=", 1) for line in out.splitlines() if "=" in line and not line.startswith("#"))
    assert env["DOMAIN"] == "zeekr-pach.borntech.online" and env["PUBLIC_BASE_URL"] == "https://zeekr-pach.borntech.online"
    assert env["APP_ENV"] == "production" and env["POSTGRES_PASSWORD"] == "pg-secret"
    assert env["CLOUDFLARE_TUNNEL_TOKEN"] == "tok123" and env["SHOP_PHONE"] == "02-111-2222"
    h = env["ADMIN_PASSWORD_HASH"]
    assert h.startswith("'$2a$") and h.endswith("'")
    assert bcrypt.checkpw(b"AdminPass123", h.strip("'").encode())
    assert out.count("\nDOMAIN=") == 1  # replaced, not duplicated


def test_make_env_non_interactive(tmp_path, monkeypatch):
    import shutil
    root = tmp_path / "evcrm"
    (root / "deploy").mkdir(parents=True)
    shutil.copy(ROOT / ".env.example", root / ".env.example")
    monkeypatch.setattr(make_env, "HERE", root)
    monkeypatch.setattr(make_env, "bcrypt_hash", lambda p: "$2a$12$fake")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    monkeypatch.setenv("EVCRM_DOMAIN", "zeekr-pach.borntech.online")
    monkeypatch.setenv("EVCRM_TUNNEL_TOKEN", "cloudflared.exe service install eyJabc")  # whole line pasted
    monkeypatch.delenv("EVCRM_SHOP_PHONE", raising=False)
    assert make_env.main() == 0
    env = (root / ".env").read_text()
    assert "CLOUDFLARE_TUNNEL_TOKEN=eyJabc" in env and "DOMAIN=zeekr-pach.borntech.online" in env
    assert make_env.main() == 1  # never overwrites
