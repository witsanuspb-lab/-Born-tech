"""Builds the production Notifier from settings. Providers are added in later build steps."""
from __future__ import annotations

from ..settings import Settings


class NoProviderConfigured(RuntimeError):
    pass


def build_notifier(settings: Settings):
    raise NoProviderConfigured(
        "no LINE or email provider configured; set LINE_* / EMAIL_* in .env or use --dry-run")
