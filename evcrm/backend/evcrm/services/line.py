"""LINE Messaging API + LINE Login helpers.

Quota rules that shape this module:
- push      -> consumes OA monthly quota (counted per recipient). Logged with counts_quota=True.
- reply     -> free. Used for everything the customer starts (chat, postbacks, rich menu).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import uuid
from typing import Any

import httpx

from ..settings import Settings

log = logging.getLogger("evcrm.line")


def verify_signature(channel_secret: str, body: bytes, signature: str | None) -> bool:
    """X-Line-Signature = base64(HMAC-SHA256(channel_secret, raw_body))."""
    if not channel_secret or not signature:
        return False
    expected = base64.b64encode(hmac.new(channel_secret.encode(), body, hashlib.sha256).digest()).decode()
    return hmac.compare_digest(expected, signature)


class LineError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"LINE {status}: {message}")
        self.status = status
        self.message = message

    @property
    def quota_exhausted(self) -> bool:
        return self.status == 429 and "monthly limit" in self.message.lower()


class LineClient:
    def __init__(self, settings: Settings, http: httpx.Client | None = None):
        self.s = settings
        self.http = http or httpx.Client(base_url=settings.line_api_base, timeout=15)

    @property
    def configured(self) -> bool:
        return bool(self.s.line_channel_access_token and self.s.line_channel_secret)

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.s.line_channel_access_token}", **(extra or {})}

    def _post(self, path: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> dict:
        r = self.http.post(path, json=payload, headers=self._headers(headers))
        if r.status_code == 409 and headers and "X-Line-Retry-Key" in headers:
            return {"sentMessages": [], "duplicate": True}  # already accepted earlier: not a new send
        if r.status_code >= 400:
            try:
                msg = r.json().get("message", r.text)
            except ValueError:
                msg = r.text
            raise LineError(r.status_code, msg)
        return r.json() if r.content else {}

    def push(self, to: str, messages: list[dict], retry_key: uuid.UUID | None = None) -> str | None:
        """Returns the provider message id. retry_key makes LINE dedupe a resend for 24h."""
        headers = {"X-Line-Retry-Key": str(retry_key)} if retry_key else None
        body = self._post("/v2/bot/message/push", {"to": to, "messages": messages}, headers)
        sent = body.get("sentMessages") or []
        return sent[0].get("id") if sent else ("duplicate" if body.get("duplicate") else None)

    def reply(self, reply_token: str, messages: list[dict]) -> None:
        self._post("/v2/bot/message/reply", {"replyToken": reply_token, "messages": messages[:5]})

    def quota(self) -> dict:
        """Live numbers from LINE: {'limit': int|None, 'used': int}."""
        q = self.http.get("/v2/bot/message/quota", headers=self._headers()).json()
        c = self.http.get("/v2/bot/message/quota/consumption", headers=self._headers()).json()
        return {"limit": q.get("value"), "type": q.get("type"), "used": c.get("totalUsage")}

    def verify_id_token(self, id_token: str) -> str:
        """Verify a LIFF ID token with LINE Login; returns the user id (sub)."""
        if (not self.s.line_login_channel_id and self.s.app_env != "production"
                and id_token.startswith("dev:")):
            return id_token[4:]  # local development without LINE
        r = self.http.post("/oauth2/v2.1/verify",
                           data={"id_token": id_token, "client_id": self.s.line_login_channel_id})
        if r.status_code != 200:
            raise LineError(r.status_code, "invalid id token")
        sub = r.json().get("sub")
        if not sub:
            raise LineError(400, "id token has no subject")
        return sub


def text(msg: str, quick_replies: list[tuple[str, str]] | None = None) -> dict:
    m: dict[str, Any] = {"type": "text", "text": msg[:5000]}
    if quick_replies:
        m["quickReply"] = {"items": [
            {"type": "action", "action": {"type": "postback", "label": label[:20], "data": data,
                                          "displayText": label}}
            for label, data in quick_replies[:13]]}
    return m


def liff_url(settings: Settings) -> str:
    return f"https://liff.line.me/{settings.line_liff_id}" if settings.line_liff_id \
        else f"{settings.public_base_url}/liff/register"
