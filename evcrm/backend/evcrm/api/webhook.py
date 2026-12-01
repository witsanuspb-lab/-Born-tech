"""POST /line/webhook. Signature is verified before anything else is read.

Everything here answers with the reply API (free, no quota). Customer actions
are logged as interactions so staff see them on the customer record.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Customer, Interaction, Policy, PolicyStatus, ReminderChannel, Vehicle
from ..services.flex import register_bubble
from ..services.line import LineClient, LineError, liff_url, text, verify_signature
from ..services.messages import KIND_LABEL
from ..services.notify import log_message
from ..settings import get_settings
from ..timeutil import local_today, parse_loose_date, thai_date
from .liff import get_line_client

log = logging.getLogger("evcrm.webhook")
router = APIRouter(tags=["line"])

MENU = [("ต่อประกัน", "action=renew"), ("นัดเข้าศูนย์", "action=service"), ("คุยกับพนักงาน", "action=staff")]


@router.post("/line/webhook")
async def line_webhook(request: Request, db: Session = Depends(get_db),
                       line: LineClient = Depends(get_line_client)):
    raw = await request.body()
    if not verify_signature(get_settings().line_channel_secret, raw, request.headers.get("x-line-signature")):
        raise HTTPException(401, "bad signature")
    try:
        payload = json.loads(raw)
    except ValueError as e:
        raise HTTPException(400, "bad json") from e

    for event in payload.get("events", []):
        try:
            handle_event(db, line, event)
            db.commit()
        except Exception:  # one bad event must not make LINE retry the whole batch
            db.rollback()
            log.exception("webhook event failed: %s", event.get("type"))
    return {"ok": True}


def handle_event(db: Session, line: LineClient, event: dict) -> None:
    user_id = (event.get("source") or {}).get("userId")
    if not user_id:
        return
    customer = db.scalar(select(Customer).where(Customer.line_user_id == user_id))
    token = event.get("replyToken")
    etype = event.get("type")

    def reply(*messages: dict) -> None:
        if not token:
            return
        try:
            line.reply(token, list(messages))
            log_message(db, channel=ReminderChannel.line, kind="reply", recipient=user_id,
                        customer_id=customer.id if customer else None, counts_quota=False)
        except LineError as e:
            log.warning("reply failed: %s", e)

    def note(itype: str, body: str | None, policy_id: int | None = None) -> None:
        if customer:
            db.add(Interaction(customer_id=customer.id, policy_id=policy_id, type=itype, body=body,
                               actor="customer"))

    if etype == "follow":
        if customer:
            note("line_follow", "เพิ่มเพื่อนอีกครั้ง")
            reply(text(f"ยินดีต้อนรับกลับค่ะ คุณ{customer.full_name}", MENU))
        else:
            reply(register_bubble(liff_url(get_settings())))
        return
    if etype == "unfollow":
        note("line_unfollow", "บล็อก/ลบเพื่อน OA")
        return
    if customer is None:  # not linked yet: everything leads to registration
        if etype in ("message", "postback"):
            reply(register_bubble(liff_url(get_settings())))
        return

    if etype == "message":
        msg = event.get("message") or {}
        if msg.get("type") != "text":
            note("line_in", f"[{msg.get('type')}]")
            return
        body = msg.get("text", "")
        date = parse_loose_date(body.strip())
        if date:
            # customer answering an estimated-date question; staff confirm before editing
            note("date_reply", f"ลูกค้าแจ้งวันที่: {body} ({date.isoformat()})")
            reply(text(f"ได้รับวันที่ {thai_date(date)} แล้วค่ะ พนักงานจะตรวจสอบและอัปเดตให้ค่ะ"))
        else:
            note("line_in", body)  # staff answer in the OA chat; no auto-reply noise
        return

    if etype == "postback":
        data = {k: v[0] for k, v in parse_qs((event.get("postback") or {}).get("data", "")).items()}
        action = data.get("action")
        policy = _own_policy(db, customer, data.get("policy"))
        if action == "quote":
            note("quote_request", "ขอใบเสนอราคาจากข้อความเตือน", policy.id if policy else None)
            reply(text("รับเรื่องแล้วค่ะ พนักงานจะส่งใบเสนอราคาในแชทนี้ภายในวันทำการค่ะ "
                       "ถ้าต้องการปรับความคุ้มครองหรือทุนประกัน พิมพ์บอกได้เลยค่ะ"))
        elif action == "confirm_date":
            note("confirm_date_request", None, policy.id if policy else None)
            reply(text("รบกวนพิมพ์วันที่ครบกำหนดตามเล่มทะเบียนรถ เช่น 15/03/2569 ค่ะ"))
        elif action == "renew":
            items = _upcoming(db, customer)
            note("quote_request", "กดเมนูต่อประกัน")
            lines = [f"• {KIND_LABEL[p.kind]} {v.plate or v.model or ''} ครบ {thai_date(p.end_date)}"
                     + (" (ประมาณ)" if p.is_estimated else "") for p, v in items]
            head = ("รายการของคุณที่ใกล้ครบกำหนด:\n" + "\n".join(lines) + "\n\n") if lines else ""
            reply(text(head + "พนักงานจะส่งใบเสนอราคาในแชทนี้ค่ะ ต้องการต่อรายการไหน พิมพ์บอกได้เลยค่ะ"))
        elif action == "service":
            note("service_request", "กดเมนูนัดเข้าศูนย์")
            s = get_settings()
            reply(text("ต้องการนัดเข้าศูนย์วันไหน ช่วงเช้าหรือบ่าย พิมพ์บอกได้เลยค่ะ"
                       + (f" หรือโทร {s.shop_phone}" if s.shop_phone else "")))
        elif action == "staff":
            note("staff_request", "ขอคุยกับพนักงาน")
            hours = get_settings().shop_hours
            reply(text("พนักงานจะตอบกลับในแชทนี้เร็วที่สุดค่ะ" + (f" (เวลาทำการ {hours})" if hours else "")))


def _own_policy(db: Session, customer: Customer, policy_id: str | None) -> Policy | None:
    if not policy_id or not policy_id.isdigit():
        return None
    p = db.get(Policy, int(policy_id))
    return p if p is not None and p.vehicle.customer_id == customer.id else None


def _upcoming(db: Session, customer: Customer, days: int = 90):
    limit = local_today() + dt.timedelta(days=days)
    return db.execute(select(Policy, Vehicle).join(Vehicle).where(
        Vehicle.customer_id == customer.id, Policy.status == PolicyStatus.active,
        Policy.end_date <= limit).order_by(Policy.end_date)).all()
