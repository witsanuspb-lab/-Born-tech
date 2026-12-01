"""LIFF registration at vehicle delivery: phone + OTP binds line_user_id to a customer,
and records two separate PDPA consents (service / marketing) with text version."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import consent_text
from ..db import get_db
from ..models import Consent, ConsentPurpose, Customer, Interaction
from ..phone import is_valid_thai_phone, normalize_phone
from ..services import otp
from ..services.line import LineClient, LineError
from ..settings import get_settings
from .deps import require_admin

router = APIRouter(tags=["liff"])


def get_line_client() -> LineClient:
    return LineClient(get_settings())


def client_ip(request: Request) -> str | None:
    """Customer IP. Caddy sets X-Real-IP to the address it trusts (Cloudflare's CF-Connecting-IP
    when proxied, else the TCP peer); a client-supplied X-Forwarded-For can't override it."""
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None)


def _line_user(client: LineClient, id_token: str) -> str:
    try:
        return client.verify_id_token(id_token)
    except LineError as e:
        raise HTTPException(401, "ยืนยันตัวตน LINE ไม่สำเร็จ กรุณาเปิดจากแอป LINE อีกครั้ง") from e


def _customer_by_phone(db: Session, raw_phone: str) -> tuple[str, Customer]:
    phone = normalize_phone(raw_phone)
    if not is_valid_thai_phone(phone):
        raise HTTPException(422, "เบอร์โทรไม่ถูกต้อง")
    c = db.scalar(select(Customer).where(Customer.phone == phone).order_by(Customer.id).limit(1))
    if c is None:
        raise HTTPException(404, "ไม่พบเบอร์นี้ในระบบ กรุณาใช้เบอร์ที่ให้ไว้ตอนซื้อรถ หรือติดต่อพนักงาน")
    return phone, c


@router.get("/liff/config")
def liff_config():
    s = get_settings()
    return {"liff_id": s.line_liff_id, "text_version": s.consent_text_version,
            "consent_service": consent_text.SERVICE, "consent_marketing": consent_text.MARKETING,
            "shop_name": s.shop_name}


class OtpRequest(BaseModel):
    id_token: str
    phone: str


@router.post("/liff/otp")
def request_otp(body: OtpRequest, db: Session = Depends(get_db), line: LineClient = Depends(get_line_client)):
    user_id = _line_user(line, body.id_token)
    phone, customer = _customer_by_phone(db, body.phone)
    try:
        code = otp.issue(db, phone, user_id)
    except otp.OtpError as e:
        raise HTTPException(e.status, e.detail) from e
    via = otp.deliver(db, get_settings(), customer, code)
    db.commit()
    return {"sent_via": via, "phone_masked": f"{phone[:3]}-xxx-{phone[-4:]}"}


class RegisterIn(BaseModel):
    id_token: str
    phone: str
    otp: str
    consent_service: bool
    consent_marketing: bool
    text_version: str | None = None


@router.post("/liff/register")
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db),
             line: LineClient = Depends(get_line_client)):
    s = get_settings()
    user_id = _line_user(line, body.id_token)
    phone, customer = _customer_by_phone(db, body.phone)
    try:
        otp.check(db, phone, body.otp)
    except otp.OtpError as e:
        raise HTTPException(e.status, e.detail) from e

    other = db.scalar(select(Customer).where(Customer.line_user_id == user_id, Customer.id != customer.id))
    if other is not None:
        raise HTTPException(409, "บัญชี LINE นี้ผูกกับลูกค้ารายอื่นแล้ว กรุณาติดต่อพนักงาน")

    customer.line_user_id = user_id
    version = body.text_version or s.consent_text_version
    ip = client_ip(request)
    for purpose, granted in ((ConsentPurpose.service, body.consent_service),
                             (ConsentPurpose.marketing, body.consent_marketing)):
        db.add(Consent(customer_id=customer.id, purpose=purpose, granted=granted,
                       text_version=version, ip=ip, channel="liff"))
    db.add(Interaction(customer_id=customer.id, type="line_linked", actor="customer",
                       body=f"ผูก LINE ผ่าน LIFF (service={body.consent_service}, marketing={body.consent_marketing})"))
    db.commit()
    return {"ok": True, "customer_name": customer.full_name,
            "vehicles": [" ".join(x for x in (v.model, v.plate) if x) for v in customer.vehicles]}


@router.post("/admin/customers/{customer_id}/handover-code")
def handover_code(customer_id: int, db: Session = Depends(get_db), actor: str = Depends(require_admin)):
    """Staff-side OTP for the delivery desk: show the code, customer types it into LIFF."""
    c = db.get(Customer, customer_id)
    if c is None or not c.phone:
        raise HTTPException(404, "ลูกค้าไม่มีเบอร์โทรในระบบ")
    code = otp.issue(db, c.phone, rate_limit=False)
    db.add(Interaction(customer_id=c.id, type="handover_code", body="ออกรหัสยืนยันที่หน้าร้าน", actor=actor))
    db.commit()
    return {"code": code, "phone": c.phone, "valid_minutes": int(otp.TTL.total_seconds() // 60)}
