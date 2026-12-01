"""Phone OTP for binding a LINE account to a customer record.

Delivery: SMS gateway -> customer's email on file -> staff hand-over code
(staff reads it out at vehicle delivery from the admin screen).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import logging
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Customer, OtpCode
from ..settings import Settings
from ..timeutil import utcnow

log = logging.getLogger("evcrm.otp")
TTL = dt.timedelta(minutes=10)
MAX_ATTEMPTS = 5
MAX_PER_WINDOW = 3


class OtpError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _hash(phone: str, code: str) -> str:
    return hashlib.sha256(f"{phone}:{code}".encode()).hexdigest()


def issue(db: Session, phone: str, line_user_id: str | None = None, rate_limit: bool = True) -> str:
    since = utcnow() - TTL
    if rate_limit and (db.scalar(select(func.count(OtpCode.id)).where(
            OtpCode.phone == phone, OtpCode.created_at >= since)) or 0) >= MAX_PER_WINDOW:
        raise OtpError(429, "ขอรหัสบ่อยเกินไป กรุณารอ 10 นาที")
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(OtpCode(phone=phone, code_hash=_hash(phone, code), line_user_id=line_user_id,
                   expires_at=utcnow() + TTL, created_at=utcnow()))
    db.flush()
    return code


def check(db: Session, phone: str, code: str) -> None:
    row = db.scalar(select(OtpCode).where(OtpCode.phone == phone, OtpCode.consumed_at.is_(None))
                    .order_by(OtpCode.id.desc()).limit(1))
    if row is None:
        raise OtpError(400, "กรุณาขอรหัส OTP ก่อน")
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=dt.timezone.utc)
    if expires < utcnow():
        raise OtpError(400, "รหัสหมดอายุแล้ว กรุณาขอรหัสใหม่")
    if row.attempts >= MAX_ATTEMPTS:
        raise OtpError(429, "ใส่รหัสผิดหลายครั้งเกินไป กรุณาขอรหัสใหม่")
    row.attempts += 1
    if not hmac.compare_digest(row.code_hash, _hash(phone, code.strip())):
        db.commit()
        raise OtpError(400, "รหัสไม่ถูกต้อง")
    row.consumed_at = utcnow()


def deliver(db: Session, settings: Settings, customer: Customer, code: str) -> str:
    """Send the code; returns how it went out: sms | email | console | staff."""
    msg = f"รหัสยืนยัน {settings.shop_name}: {code} (ใช้ได้ 10 นาที)"
    if settings.sms_webhook_url:
        import httpx
        r = httpx.post(settings.sms_webhook_url, json={"to": customer.phone, "message": msg}, timeout=10,
                       headers={"Authorization": f"Bearer {settings.sms_webhook_token}"}
                       if settings.sms_webhook_token else None)
        if r.status_code < 400:
            return "sms"
        log.warning("SMS gateway failed: %s %s", r.status_code, r.text[:200])
    from .email import build_email_sender
    sender = build_email_sender(settings)
    if sender is not None and customer.email:
        sender.send(customer.email, "รหัสยืนยันการลงทะเบียน", msg)
        return "email"
    if settings.app_env != "production":
        log.warning("[dev] OTP for %s: %s", customer.phone, code)
        return "console"
    return "staff"
