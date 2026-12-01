from __future__ import annotations

from fastapi import FastAPI

from .api import admin, admin_leads, liff, pdpa, public, webhook
from .settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.app_env == "production" and not settings.admin_password:
        raise RuntimeError("ADMIN_PASSWORD must be set when APP_ENV=production")

    app = FastAPI(title="evcrm", docs_url="/docs" if settings.app_env != "production" else None)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(admin_leads.router)
    app.include_router(admin.router)
    app.include_router(liff.router)
    app.include_router(webhook.router)
    app.include_router(public.router)
    app.include_router(pdpa.router)

    return app


app = create_app()
