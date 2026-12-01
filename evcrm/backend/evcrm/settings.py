"""Runtime configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | production
    database_url: str = "postgresql+psycopg://evcrm:evcrm@localhost:5432/evcrm"
    timezone: str = "Asia/Bangkok"
    public_base_url: str = "http://localhost:3000"
    shop_name: str = "ZEEKR SRINAKARIN BY PACH"
    shop_phone: str = ""
    shop_hours: str = ""  # e.g. "ทุกวัน 9:00–18:00"; shown in LINE replies when set

    # Admin API (HTTP Basic). Required when app_env=production.
    admin_user: str = "admin"
    admin_password: str = ""

    # Reminder schedule
    reminder_offsets: str = "-60,-30,-14,-7,0,7"
    # Save LINE quota: prb/tax get only these offsets (empty = use reminder_offsets)
    reminder_offsets_compulsory: str = ""
    rollover_grace_days: int = 30

    # LINE Messaging API
    line_channel_id: str = ""
    line_channel_secret: str = ""
    line_channel_access_token: str = ""
    line_liff_id: str = ""
    line_login_channel_id: str = ""  # channel that owns the LIFF app (for ID-token verify)
    line_monthly_quota: int = 300
    line_api_base: str = "https://api.line.me"

    # Transactional email (fallback channel + OTP)
    email_provider: str = ""  # resend | brevo | "" (disabled)
    email_api_key: str = ""
    email_from: str = "noreply@example.com"
    email_from_name: str = "ZEEKR SRINAKARIN BY PACH"
    email_reply_to: str = ""

    # Optional SMS gateway for OTP / sms channel: POST {"to","message"} JSON
    sms_webhook_url: str = ""
    sms_webhook_token: str = ""

    # PDPA consent text version shown in LIFF
    consent_text_version: str = "2026-11-v1"

    @property
    def offsets(self) -> list[int]:
        return _parse_offsets(self.reminder_offsets)

    @property
    def offsets_compulsory(self) -> list[int]:
        return _parse_offsets(self.reminder_offsets_compulsory) or self.offsets


def _parse_offsets(raw: str) -> list[int]:
    return sorted({int(x) for x in raw.replace(" ", "").split(",") if x})


@lru_cache
def get_settings() -> Settings:
    return Settings()
