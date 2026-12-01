"""Transactional email via Resend or Brevo HTTP APIs (never Gmail SMTP).

Sent from EMAIL_FROM (noreply@your-domain) with Reply-To set to a real inbox,
so customers can simply answer the reminder.
"""
from __future__ import annotations

import html

import httpx

from ..settings import Settings

PROVIDERS = {
    "resend": "https://api.resend.com",
    "brevo": "https://api.brevo.com",
}


class EmailError(Exception):
    pass


class EmailSender:
    def __init__(self, settings: Settings, http: httpx.Client | None = None):
        self.s = settings
        self.provider = settings.email_provider.lower()
        if self.provider not in PROVIDERS:
            raise ValueError(f"EMAIL_PROVIDER must be one of {sorted(PROVIDERS)}")
        self.http = http or httpx.Client(base_url=PROVIDERS[self.provider], timeout=15)

    def send(self, to: str, subject: str, body: str) -> str | None:
        """Returns the provider message id."""
        html_body = "<div style='font-family:sans-serif;font-size:15px;line-height:1.6'>" + \
            html.escape(body).replace("\n", "<br>") + "</div>"
        if self.provider == "resend":
            payload = {
                "from": f"{self.s.email_from_name} <{self.s.email_from}>",
                "to": [to], "subject": subject, "text": body, "html": html_body,
                **({"reply_to": self.s.email_reply_to} if self.s.email_reply_to else {}),
            }
            r = self.http.post("/emails", json=payload,
                               headers={"Authorization": f"Bearer {self.s.email_api_key}"})
            key = "id"
        else:  # brevo
            payload = {
                "sender": {"name": self.s.email_from_name, "email": self.s.email_from},
                "to": [{"email": to}], "subject": subject, "textContent": body, "htmlContent": html_body,
                **({"replyTo": {"email": self.s.email_reply_to}} if self.s.email_reply_to else {}),
            }
            r = self.http.post("/v3/smtp/email", json=payload, headers={"api-key": self.s.email_api_key})
            key = "messageId"
        if r.status_code >= 400:
            raise EmailError(f"{self.provider} {r.status_code}: {r.text[:300]}")
        return (r.json() if r.content else {}).get(key)


def build_email_sender(settings: Settings) -> EmailSender | None:
    if not settings.email_provider or not settings.email_api_key:
        return None
    return EmailSender(settings)
