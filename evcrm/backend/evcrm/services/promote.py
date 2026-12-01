"""Promote one staged leads_raw row into customer / vehicle / policies."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Consent, ConsentPurpose, Customer, CustomerStage, Interaction, LeadRaw, Policy, Vehicle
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

    # stage: what staff picked; otherwise a car means an existing customer (ลูกค้าเก่า), else new.
    # A merged customer keeps their stage unless staff picked one.
    if merged:
        if data.stage is not None:
            set_stage(db, customer, data.stage, actor, note=None)
    else:
        customer.stage = data.stage or (CustomerStage.existing if vehicle is not None else CustomerStage.new)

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
                       body=f"นำเข้าจาก leads_raw #{lead.id} ({lead.source or '-'}) · {STAGE_LABEL[customer.stage]}",
                       actor=actor))
    lead.processed = True
    db.commit()
    return PromoteOut(customer_id=customer.id, vehicle_id=vehicle.id if vehicle else None,
                      policy_ids=policy_ids, merged=merged)


STAGE_LABEL = {CustomerStage.new: "ลูกค้าใหม่", CustomerStage.booked: "ลูกค้าจอง", CustomerStage.existing: "ลูกค้าเก่า"}


def set_stage(db: Session, customer: Customer, stage: CustomerStage, actor: str, note: str | None) -> bool:
    """Move a customer to new / booked / existing and keep the change in their history."""
    changed = customer.stage != stage
    if not changed and not note:
        return False
    old = customer.stage
    customer.stage = stage
    body = STAGE_LABEL[stage] if old is None or not changed else f"{STAGE_LABEL[old]} → {STAGE_LABEL[stage]}"
    if note and note.strip():
        body += f" · {note.strip()}"
    if customer.id is not None:
        db.add(Interaction(customer_id=customer.id, type="stage", body=body, actor=actor))
    return changed
