from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from ..settings import get_settings

_basic = HTTPBasic(auto_error=False, realm="evcrm admin")


def require_admin(creds: HTTPBasicCredentials | None = Depends(_basic)) -> str:
    """HTTP Basic check for /admin/*. Returns the actor name used in audit logs.

    With no ADMIN_PASSWORD outside production (local dev / tests) the check is open.
    """
    s = get_settings()
    if not s.admin_password and s.app_env != "production":
        return f"admin:{creds.username}" if creds else "admin"
    if creds is None or not (
        secrets.compare_digest(creds.username.encode(), s.admin_user.encode())
        and secrets.compare_digest(creds.password.encode(), s.admin_password.encode())
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                            headers={"WWW-Authenticate": 'Basic realm="evcrm admin"'})
    return f"admin:{creds.username}"
