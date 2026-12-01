from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import (
    Customer,
    CustomerStage,
    Interaction,
    Policy,
    PolicyStatus,
    Reminder,
    Vehicle,
)
from ..phone import normalize_phone
from ..schemas import (
    CustomerIn,
    CustomerOut,
    CustomerPatch,
    LostIn,
    PolicyCreate,
    PolicyOut,
    PolicyPatch,
    RenewIn,
    StageIn,
    VehicleCreate,
    VehicleIn,
    VehicleOut,
)
from ..services import policies as pol
from ..services.promote import set_stage
from ..services.stats import compute_stats
from ..settings import get_settings
from ..timeutil import local_today
from .deps import require_admin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _get(db: Session, model, obj_id: int):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, f"{model.__tablename__} {obj_id} not found")
    return obj


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, "ข้อมูลซ้ำกับที่มีอยู่ (เช่น เลขตัวถัง หรือ LINE)") from e


# ---------------------------------------------------------------- expiring
def bucket_for(days_left: int) -> str:
    if days_left < 0:
        return "overdue"
    for limit in (7, 14, 30, 60):
        if days_left <= limit:
            return f"D-{limit}"
    return "later"


class ExpiringItem(BaseModel):
    policy_id: int
    kind: str
    tier: str | None
    insurer: str | None
    premium: float | None
    end_date: dt.date
    days_left: int
    bucket: str
    is_estimated: bool
    customer_id: int
    full_name: str
    phone: str | None
    line_linked: bool
    vehicle_id: int
    model: str | None
    plate: str | None
    last_reminder: str | None


@router.get("/expiring", response_model=list[ExpiringItem])
def expiring(days: int = Query(60, ge=0, le=366), overdue_days: int = Query(30, ge=0, le=366),
             db: Session = Depends(get_db)):
    """Call queue: active policies ending within `days` (plus recent overdue), soonest first."""
    today = local_today()
    rows = db.execute(
        select(Policy, Vehicle, Customer)
        .join(Vehicle, Policy.vehicle_id == Vehicle.id)
        .join(Customer, Vehicle.customer_id == Customer.id)
        .where(Policy.status == PolicyStatus.active,
               Policy.end_date <= today + dt.timedelta(days=days),
               Policy.end_date >= today - dt.timedelta(days=overdue_days))
        .order_by(Policy.end_date, Customer.id)
    ).all()
    last = {}
    if rows:
        for r in db.scalars(select(Reminder).where(Reminder.policy_id.in_([p.id for p, _, _ in rows]))
                            .order_by(Reminder.scheduled_for)):
            last[r.policy_id] = f"{r.offset_days:+d} {r.status.value}"
    out = []
    for p, v, c in rows:
        left = (p.end_date - today).days
        out.append(ExpiringItem(
            policy_id=p.id, kind=p.kind.value, tier=p.tier.value if p.tier else None,
            insurer=p.insurer, premium=float(p.premium) if p.premium is not None else None,
            end_date=p.end_date, days_left=left, bucket=bucket_for(left), is_estimated=p.is_estimated,
            customer_id=c.id, full_name=c.full_name, phone=c.phone, line_linked=bool(c.line_user_id),
            vehicle_id=v.id, model=v.model, plate=v.plate, last_reminder=last.get(p.id),
        ))
    return out


@router.get("/stats")
def stats(live: bool = False, db: Session = Depends(get_db)):
    """Renewal rate, commission booked, LINE quota used."""
    from ..services.notify import line_quota_used
    s = get_settings()
    out = compute_stats(db)
    out["line_quota_used"] = line_quota_used(db, s)
    out["line_quota_limit"] = s.line_monthly_quota
    if live:
        from ..services.line import LineClient
        client = LineClient(s)
        if client.configured:
            try:
                out["line_quota_live"] = client.quota()
            except Exception as e:  # LINE down must not break the dashboard
                out["line_quota_live"] = {"error": str(e)}
    return out


# ---------------------------------------------------------------- customers
@router.get("/customers/counts")
def customer_counts(db: Session = Depends(get_db)):
    """How many customers in each group, for the tabs on the customers page."""
    counts = {s.value: 0 for s in CustomerStage}
    for stage, n in db.execute(select(Customer.stage, func.count(Customer.id)).group_by(Customer.stage)):
        counts[stage.value] = n
    return {**counts, "all": sum(counts.values())}


@router.get("/customers")
def list_customers(q: str | None = None, stage: CustomerStage | None = None, limit: int = 100, offset: int = 0,
                   db: Session = Depends(get_db)):
    """Newest first. Each row adds the latest activity (test-drive request, call note...) and car count."""
    stmt = select(Customer).order_by(Customer.id.desc()).limit(min(limit, 500)).offset(offset)
    if stage is not None:
        stmt = stmt.where(Customer.stage == stage)
    if q:
        like = f"%{q.strip()}%"
        phone = normalize_phone(q)
        stmt = stmt.outerjoin(Vehicle).where(or_(
            Customer.full_name.ilike(like), Customer.email.ilike(like), Vehicle.plate.ilike(like),
            Customer.phone.like(f"%{phone}%") if phone else False,
        )).distinct()
    customers = db.scalars(stmt).all()
    ids = [c.id for c in customers]
    latest: dict[int, Interaction] = {}
    cars: dict[int, int] = {}
    if ids:
        for i in db.scalars(select(Interaction).where(Interaction.customer_id.in_(ids))
                            .order_by(Interaction.created_at.desc(), Interaction.id.desc())):
            # the bookkeeping "import" row is only shown when there is nothing more useful
            cur = latest.get(i.customer_id)
            if cur is None or (cur.type == "import" and i.type != "import"):
                latest[i.customer_id] = i
        for cid, n in db.execute(select(Vehicle.customer_id, func.count(Vehicle.id))
                                 .where(Vehicle.customer_id.in_(ids)).group_by(Vehicle.customer_id)):
            cars[cid] = n
    out = []
    for c in customers:
        i = latest.get(c.id)
        out.append({**CustomerOut.model_validate(c).model_dump(), "vehicles": cars.get(c.id, 0),
                    "last_activity": {"type": i.type, "body": i.body, "created_at": i.created_at} if i else None})
    return out


@router.post("/customers", response_model=CustomerOut, status_code=201)
def create_customer(body: CustomerIn, db: Session = Depends(get_db)):
    c = Customer(**{**body.model_dump(), "phone": normalize_phone(body.phone)})
    db.add(c)
    _commit(db)
    return c


@router.get("/customers/{customer_id}")
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    c = db.scalar(select(Customer).where(Customer.id == customer_id).options(
        selectinload(Customer.vehicles).selectinload(Vehicle.policies),
        selectinload(Customer.consents), selectinload(Customer.interactions)))
    if c is None:
        raise HTTPException(404, "not found")
    return {
        **CustomerOut.model_validate(c).model_dump(),
        "vehicles": [{**VehicleOut.model_validate(v).model_dump(),
                      "policies": [PolicyOut.model_validate(p).model_dump() for p in
                                   sorted(v.policies, key=lambda p: p.end_date, reverse=True)]}
                     for v in c.vehicles],
        "consents": [{"purpose": x.purpose.value, "granted": x.granted, "text_version": x.text_version,
                      "granted_at": x.granted_at, "channel": x.channel} for x in c.consents],
        "interactions": [{"id": i.id, "type": i.type, "body": i.body, "created_at": i.created_at,
                          "actor": i.actor, "policy_id": i.policy_id}
                         for i in sorted(c.interactions, key=lambda i: i.id, reverse=True)],
    }


@router.patch("/customers/{customer_id}", response_model=CustomerOut)
def patch_customer(customer_id: int, body: CustomerPatch, db: Session = Depends(get_db),
                   actor: str = Depends(require_admin)):
    c = _get(db, Customer, customer_id)
    data = body.model_dump(exclude_unset=True)
    if "phone" in data:
        data["phone"] = normalize_phone(data["phone"])
    stage = data.pop("stage", None)
    for k, v in data.items():
        setattr(c, k, v)
    if stage is not None:
        set_stage(db, c, stage, actor, note=None)
    _commit(db)
    return c


@router.delete("/customers/{customer_id}", status_code=204)
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, Customer, customer_id))
    _commit(db)
    return Response(status_code=204)


@router.post("/customers/{customer_id}/stage", response_model=CustomerOut)
def change_stage(customer_id: int, body: StageIn, db: Session = Depends(get_db),
                 actor: str = Depends(require_admin)):
    """ลูกค้าใหม่ / ลูกค้าจอง / ลูกค้าเก่า, with an optional note (e.g. booking details) kept in history."""
    c = _get(db, Customer, customer_id)
    set_stage(db, c, body.stage, actor, body.note)
    _commit(db)
    return c


class InteractionIn(BaseModel):
    type: str = "note"
    body: str
    policy_id: int | None = None


@router.post("/customers/{customer_id}/interactions", status_code=201)
def add_interaction(customer_id: int, body: InteractionIn, db: Session = Depends(get_db),
                    actor: str = Depends(require_admin)):
    _get(db, Customer, customer_id)
    i = Interaction(customer_id=customer_id, actor=actor, **body.model_dump())
    db.add(i)
    _commit(db)
    return {"id": i.id}


# ---------------------------------------------------------------- vehicles
@router.get("/vehicles", response_model=list[VehicleOut])
def list_vehicles(customer_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Vehicle).order_by(Vehicle.id.desc()).limit(500)
    if customer_id:
        stmt = stmt.where(Vehicle.customer_id == customer_id)
    return db.scalars(stmt).all()


@router.post("/vehicles", response_model=VehicleOut, status_code=201)
def create_vehicle(body: VehicleCreate, db: Session = Depends(get_db), actor: str = Depends(require_admin)):
    customer = _get(db, Customer, body.customer_id)
    v = Vehicle(**{**body.model_dump(), "vin": (body.vin or "").strip().upper() or None})
    db.add(v)
    db.flush()
    pol.ensure_estimated_policies(db, v)
    # a car in the system means they took delivery: ลูกค้าใหม่/ลูกค้าจอง -> ลูกค้าเก่า
    set_stage(db, customer, CustomerStage.existing, actor,
              note=f"รับรถ {v.model or ''} {v.plate or ''}".strip() if customer.stage != CustomerStage.existing else None)
    _commit(db)
    return v


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    return _get(db, Vehicle, vehicle_id)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def patch_vehicle(vehicle_id: int, body: VehicleIn, db: Session = Depends(get_db)):
    v = _get(db, Vehicle, vehicle_id)
    data = body.model_dump(exclude_unset=True)
    reg_changed = "registered_on" in data and data["registered_on"] != v.registered_on
    for k, val in data.items():
        setattr(v, k, val.strip().upper() if k == "vin" and val else val)
    if reg_changed:
        pol.reestimate_after_registration_change(db, v)
    _commit(db)
    return v


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, Vehicle, vehicle_id))
    _commit(db)
    return Response(status_code=204)


# ---------------------------------------------------------------- policies
@router.get("/policies", response_model=list[PolicyOut])
def list_policies(vehicle_id: int | None = None, status: PolicyStatus | None = None,
                  db: Session = Depends(get_db)):
    stmt = select(Policy).order_by(Policy.end_date).limit(1000)
    if vehicle_id:
        stmt = stmt.where(Policy.vehicle_id == vehicle_id)
    if status:
        stmt = stmt.where(Policy.status == status)
    return db.scalars(stmt).all()


@router.post("/policies", response_model=PolicyOut, status_code=201)
def create_policy(body: PolicyCreate, db: Session = Depends(get_db)):
    _get(db, Vehicle, body.vehicle_id)
    # a real policy replaces an active estimate of the same kind
    for old in db.scalars(select(Policy).where(
            Policy.vehicle_id == body.vehicle_id, Policy.kind == body.kind,
            Policy.status == PolicyStatus.active, Policy.is_estimated.is_(True))):
        pol.skip_pending_reminders(db, old, "replaced by real policy")
        db.delete(old)
    p = Policy(**body.model_dump())
    db.add(p)
    _commit(db)
    return p


@router.get("/policies/{policy_id}", response_model=PolicyOut)
def get_policy(policy_id: int, db: Session = Depends(get_db)):
    return _get(db, Policy, policy_id)


@router.patch("/policies/{policy_id}", response_model=PolicyOut)
def patch_policy(policy_id: int, body: PolicyPatch, db: Session = Depends(get_db)):
    """Inline edit. Changing end_date confirms it (is_estimated=false unless sent)."""
    p = _get(db, Policy, policy_id)
    data = body.model_dump(exclude_unset=True)
    if "end_date" in data and data["end_date"] is not None:
        pol.change_end_date(db, p, data.pop("end_date"), still_estimated=data.pop("is_estimated", False))
    if data.get("status") and data["status"] != PolicyStatus.active:
        pol.skip_pending_reminders(db, p, f"status -> {data['status'].value}")
    for k, v in data.items():
        setattr(p, k, v)
    _commit(db)
    return p


@router.delete("/policies/{policy_id}", status_code=204)
def delete_policy(policy_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, Policy, policy_id))
    _commit(db)
    return Response(status_code=204)


@router.post("/policies/{policy_id}/renew", response_model=PolicyOut)
def renew(policy_id: int, body: RenewIn, db: Session = Depends(get_db), actor: str = Depends(require_admin)):
    """Close the current policy (renewed) and open next year's, carrying the insurer."""
    p = _get(db, Policy, policy_id)
    try:
        nxt = pol.renew_policy(db, p, body, actor)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    _commit(db)
    return nxt


@router.post("/policies/{policy_id}/lost", response_model=PolicyOut)
def lost(policy_id: int, body: LostIn, db: Session = Depends(get_db), actor: str = Depends(require_admin)):
    """Mark as lost with a reason. Returns next year's estimated policy."""
    p = _get(db, Policy, policy_id)
    try:
        nxt = pol.mark_lost(db, p, body.reason, actor)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    _commit(db)
    return nxt
