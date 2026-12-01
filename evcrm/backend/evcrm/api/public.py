"""Storefront API: catalog + enquiry / test-drive form.

Leads land in leads_raw (source='storefront') and go through the same promote
flow as legacy imports, so there is exactly one way into `customers`.
"""
from __future__ import annotations

import datetime as dt
import time
from collections import defaultdict, deque
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CatalogModel, LeadRaw
from ..phone import is_valid_thai_phone, normalize_phone
from ..settings import get_settings
from .deps import require_admin
from .liff import client_ip

router = APIRouter(tags=["public"])


class CatalogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    model: str
    variant: str | None
    price: Decimal | None
    range_km: int | None
    battery_kwh: Decimal | None
    seats: int | None
    image_url: str | None
    blurb: str | None
    brand: str | None
    tagline: str | None
    power_hp: int | None
    accel_s: Decimal | None
    drivetrain: str | None
    range_standard: str | None
    wheel_in: int | None
    brochure_url: str | None
    source_url: str | None
    photos: list[dict[str, str]] | None = None


@router.get("/public/vehicles", response_model=list[CatalogOut])
def catalog(db: Session = Depends(get_db)):
    return db.scalars(select(CatalogModel).where(CatalogModel.active.is_(True))
                      .order_by(CatalogModel.sort, CatalogModel.id)).all()


class LeadIn(BaseModel):
    kind: Literal["test_drive", "enquiry"] = "enquiry"
    full_name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=9, max_length=20)
    email: str | None = Field(None, max_length=200)
    model: str | None = Field(None, max_length=200)
    preferred_date: dt.date | None = None
    message: str | None = Field(None, max_length=2000)
    consent_contact: bool
    consent_marketing: bool = False
    website: str | None = None  # honeypot: humans never see this field


_hits: dict[str, deque] = defaultdict(deque)
RATE_N, RATE_WINDOW = 5, 600.0


def _rate_limited(ip: str) -> bool:
    now = time.monotonic()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_N:
        return True
    q.append(now)
    return False


@router.post("/public/leads", status_code=201)
def create_lead(body: LeadIn, request: Request, db: Session = Depends(get_db)):
    if body.website:  # bot filled the honeypot: pretend success, store nothing
        return {"ok": True}
    if not body.consent_contact:
        raise HTTPException(422, "กรุณายินยอมให้ติดต่อกลับ เพื่อให้เราตอบคำถามได้")
    phone = normalize_phone(body.phone)
    if not is_valid_thai_phone(phone):
        raise HTTPException(422, "เบอร์โทรไม่ถูกต้อง")
    ip = client_ip(request) or "?"
    if _rate_limited(ip):
        raise HTTPException(429, "ส่งข้อมูลบ่อยเกินไป กรุณาลองใหม่ภายหลังหรือโทรหาเรา")

    blob = body.model_dump(mode="json", exclude={"website"})
    blob.update(phone=phone, ip=ip, consent_text_version=get_settings().consent_text_version)
    lead = LeadRaw(blob=blob, source="storefront")
    db.add(lead)
    db.commit()
    return {"ok": True, "id": lead.id}


# ---------------------------------------------------------------- admin catalog
class CatalogIn(BaseModel):
    model: str
    variant: str | None = None
    price: Decimal | None = None
    range_km: int | None = None
    battery_kwh: Decimal | None = None
    seats: int | None = None
    image_url: str | None = None
    blurb: str | None = None
    active: bool = True
    sort: int = 0
    brand: str | None = None
    tagline: str | None = None
    power_hp: int | None = None
    accel_s: Decimal | None = None
    drivetrain: str | None = None
    range_standard: str | None = None
    wheel_in: int | None = None
    brochure_url: str | None = None
    source_url: str | None = None
    photos: list[dict[str, str]] | None = None


@router.get("/admin/catalog", response_model=list[CatalogOut], dependencies=[Depends(require_admin)])
def admin_catalog(db: Session = Depends(get_db)):
    return db.scalars(select(CatalogModel).order_by(CatalogModel.sort, CatalogModel.id)).all()


@router.post("/admin/catalog", response_model=CatalogOut, status_code=201, dependencies=[Depends(require_admin)])
def add_catalog(body: CatalogIn, db: Session = Depends(get_db)):
    m = CatalogModel(**body.model_dump())
    db.add(m)
    db.commit()
    return m


@router.patch("/admin/catalog/{item_id}", response_model=CatalogOut, dependencies=[Depends(require_admin)])
def patch_catalog(item_id: int, body: CatalogIn, db: Session = Depends(get_db)):
    m = db.get(CatalogModel, item_id)
    if m is None:
        raise HTTPException(404, "not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(m, k, v)
    db.commit()
    return m
