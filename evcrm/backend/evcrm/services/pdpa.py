"""PDPA data-subject requests: export everything we hold, or erase it.

Erase modes
- anonymize (default): strip every identifier, keep the sale / policy / commission
  rows (accounting and insurer records must be retained), stop all reminders.
- hard: delete the customer and everything hanging off it.
In both modes staged leads, OTP codes and message-log recipients for that person go too.
"""
from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import (
    Customer,
    Interaction,
    LeadRaw,
    MessageLog,
    OtpCode,
    PolicyStatus,
    Reminder,
)
from .policies import skip_pending_reminders

ERASED_NAME = "[ลบข้อมูลตามคำขอ PDPA]"


def _d(v):
    return v.isoformat() if hasattr(v, "isoformat") else (float(v) if v.__class__.__name__ == "Decimal" else v)


def _row(obj, cols: list[str]) -> dict:
    out = {}
    for c in cols:
        v = getattr(obj, c)
        out[c] = v.value if hasattr(v, "value") else (_d(v) if v is not None else None)
    return out


def export_customer(db: Session, c: Customer) -> dict:
    policies = [p for v in c.vehicles for p in v.policies]
    reminders = db.scalars(select(Reminder).where(Reminder.policy_id.in_([p.id for p in policies]))).all() \
        if policies else []
    messages = db.scalars(select(MessageLog).where(MessageLog.customer_id == c.id)).all()
    return {
        "customer": _row(c, ["id", "full_name", "phone", "email", "line_user_id", "address", "note", "created_at"]),
        "consents": [_row(x, ["purpose", "granted", "text_version", "granted_at", "ip", "channel"]) for x in c.consents],
        "vehicles": [_row(v, ["id", "model", "variant", "color", "vin", "plate", "registered_on", "delivered_on",
                              "price", "battery_warranty_until"]) for v in c.vehicles],
        "policies": [_row(p, ["id", "vehicle_id", "kind", "tier", "insurer", "policy_no", "start_date", "end_date",
                              "premium", "is_estimated", "status"]) for p in policies],
        "reminders": [_row(r, ["policy_id", "offset_days", "end_date", "purpose", "channel", "scheduled_for",
                               "sent_at", "status"]) for r in reminders],
        "interactions": [_row(i, ["type", "body", "created_at", "actor"]) for i in c.interactions],
        "messages": [_row(m, ["channel", "kind", "created_at", "ok"]) for m in messages],
    }


def _leads_for(db: Session, c: Customer) -> list[LeadRaw]:
    """Staged rows mentioning this person's phone or email (JSON shapes vary, so match in Python)."""
    needles = [n for n in (c.phone, c.email) if n]
    if not needles:
        return []
    out = []
    for lead in db.scalars(select(LeadRaw)):
        flat = " ".join(str(v) for v in (lead.blob or {}).values())
        digits = "".join(ch for ch in flat if ch.isdigit())
        if any(n in flat or (n.isdigit() and n in digits) for n in needles):
            out.append(lead)
    return out


def erase_customer(db: Session, c: Customer, mode: str, actor: str) -> dict:
    if mode not in ("anonymize", "hard"):
        raise ValueError("mode must be anonymize or hard")
    leads = _leads_for(db, c)
    for lead in leads:
        db.delete(lead)
    if c.phone:
        db.execute(OtpCode.__table__.delete().where(OtpCode.phone == c.phone))
    db.execute(update(MessageLog).where(MessageLog.customer_id == c.id).values(recipient=None))

    if mode == "hard":
        db.execute(update(MessageLog).where(MessageLog.customer_id == c.id).values(customer_id=None))
        cid = c.id
        db.delete(c)
        db.flush()
        return {"mode": mode, "customer_id": cid, "leads_deleted": len(leads)}

    for v in c.vehicles:
        v.plate = None
        v.color = None
        for p in v.policies:
            if p.status == PolicyStatus.active:
                skip_pending_reminders(db, p, "pdpa erasure")
                p.status = PolicyStatus.lapsed  # no successor: we must not contact them again
            p.policy_no = None
    for x in c.consents:
        x.ip = None
    for i in list(c.interactions):
        db.delete(i)
    c.full_name, c.phone, c.email, c.line_user_id, c.address, c.note = ERASED_NAME, None, None, None, None, None
    db.flush()
    db.add(Interaction(customer_id=c.id, type="pdpa_erased", body="ลบข้อมูลส่วนบุคคลตามคำขอ", actor=actor))
    return {"mode": mode, "customer_id": c.id, "leads_deleted": len(leads)}
