"""Promote one staged leads_raw row into customer / vehicle / policies."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Consent, ConsentPurpose, Customer, Interaction, LeadRaw, Policy, Vehicle
from ..phone import normalize_phone
from ..schemas import PromoteIn, PromoteOut


class PromoteError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def promote_lead(db: Session, lead: LeadRaw, data: PromoteIn, actor: str) -> PromoteOut:
    if lead.processed:
        raise PromoteError(409, "แถวนี้ถูกนำเข้าไปแล้ว")

    phone = normalize_phone(data.phone)
    merged = False
    customer: Customer | None = None
    if data.merge_customer_id:
        customer = db.get(Customer, data.merge_customer_id)
        if customer is None:
            raise PromoteError(404, "ไม่พบลูกค้าที่จะรวมข้อมูล")
        merged = True
    elif phone:
        customer = db.scalar(select(Customer).where(Customer.phone == phone).limit(1))
        merged = customer is not None

    if customer is None:
        customer = Customer(full_name=data.full_name.strip(), phone=phone, email=data.email,
                            address=data.address, note=data.note)
        db.add(customer)
        db.flush()
    else:  # fill gaps only; never overwrite what staff already cleaned
        for field in ("email", "address", "note"):
            if getattr(customer, field) in (None, "") and getattr(data, field):
                setattr(customer, field, getattr(data, field))
        if not customer.phone and phone:
            customer.phone = phone

    vehicle = None
    if data.vehicle and any(v not in (None, "") for v in data.vehicle.model_dump().values()):
        vin = (data.vehicle.vin or "").strip().upper() or None
        if vin and db.scalar(select(Vehicle.id).where(Vehicle.vin == vin)):
            raise PromoteError(409, f"เลขตัวถัง {vin} มีอยู่ในระบบแล้ว")
        vehicle = Vehicle(customer_id=customer.id, **{**data.vehicle.model_dump(), "vin": vin})
        db.add(vehicle)
        db.flush()

    policy_ids: list[int] = []
    if data.policies:
        if vehicle is None:
            raise PromoteError(422, "ต้องระบุข้อมูลรถก่อนบันทึกประกัน")
        for p in data.policies:
            pol = Policy(vehicle_id=vehicle.id, **p.model_dump())
            db.add(pol)
            db.flush()
            policy_ids.append(pol.id)

    if vehicle is not None:
        from .policies import ensure_estimated_policies  # step 3 hook
        policy_ids += [p.id for p in ensure_estimated_policies(db, vehicle)]

    blob = lead.blob or {}
    if lead.source == "storefront":
        # the web form recorded consent at submit time: keep it, with its version and IP
        for purpose, key in ((ConsentPurpose.service, "consent_contact"),
                             (ConsentPurpose.marketing, "consent_marketing")):
            if key in blob:
                db.add(Consent(customer_id=customer.id, purpose=purpose, granted=bool(blob[key]),
                               text_version=str(blob.get("consent_text_version") or "web"),
                               ip=blob.get("ip"), channel="web"))
        if blob.get("message") or blob.get("kind"):
            db.add(Interaction(customer_id=customer.id, type=str(blob.get("kind") or "enquiry"),
                               body=" | ".join(str(blob[k]) for k in ("model", "preferred_date", "message")
                                               if blob.get(k)), actor="customer"))

    db.add(Interaction(customer_id=customer.id, type="import",
                       body=f"นำเข้าจาก leads_raw #{lead.id} ({lead.source or '-'})", actor=actor))
    lead.processed = True
    db.commit()
    return PromoteOut(customer_id=customer.id, vehicle_id=vehicle.id if vehicle else None,
                      policy_ids=policy_ids, merged=merged)
