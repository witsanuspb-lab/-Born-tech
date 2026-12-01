"""Policy rules: estimated dates, renew, lost, date corrections."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    Interaction,
    Policy,
    PolicyKind,
    PolicyStatus,
    Reminder,
    ReminderStatus,
    Vehicle,
)
from ..schemas import RenewIn
from ..timeutil import add_years, local_today

ESTIMATED_KINDS = (PolicyKind.prb, PolicyKind.tax)


def next_anniversary(registered_on: dt.date, today: dt.date) -> dt.date:
    """First anniversary of registration that is today or later (never the registration day itself)."""
    n = 1
    while add_years(registered_on, n) < today:
        n += 1
    return add_years(registered_on, n)


def ensure_estimated_policies(db: Session, vehicle: Vehicle, today: dt.date | None = None) -> list[Policy]:
    """If registration date is known but prb/tax dates are not, estimate them.

    Creates one active, is_estimated=True policy per missing kind with
    end_date = next anniversary of registered_on. Never touches real policies.
    """
    if vehicle.registered_on is None:
        return []
    today = today or local_today()
    have = set(db.scalars(select(Policy.kind).where(
        Policy.vehicle_id == vehicle.id, Policy.status == PolicyStatus.active)))
    end = next_anniversary(vehicle.registered_on, today)
    created = []
    for kind in ESTIMATED_KINDS:
        if kind not in have:
            p = Policy(vehicle_id=vehicle.id, kind=kind, end_date=end, is_estimated=True,
                       status=PolicyStatus.active)
            db.add(p)
            created.append(p)
    db.flush()
    return created


def reestimate_after_registration_change(db: Session, vehicle: Vehicle, today: dt.date | None = None) -> None:
    """registered_on was corrected: move still-estimated active policies to the new anniversary."""
    if vehicle.registered_on is None:
        return
    end = next_anniversary(vehicle.registered_on, today or local_today())
    for p in vehicle.policies:
        if p.status == PolicyStatus.active and p.is_estimated and p.kind in ESTIMATED_KINDS and p.end_date != end:
            change_end_date(db, p, end, still_estimated=True)
    ensure_estimated_policies(db, vehicle, today)


def skip_pending_reminders(db: Session, policy: Policy, reason: str) -> int:
    rows = db.scalars(select(Reminder).where(
        Reminder.policy_id == policy.id, Reminder.status == ReminderStatus.pending)).all()
    for r in rows:
        r.status, r.error = ReminderStatus.skipped, reason
    return len(rows)


def change_end_date(db: Session, policy: Policy, new_end: dt.date, still_estimated: bool = False) -> None:
    """Inline date edit. Old pending reminders are retired; the worker builds a fresh set
    keyed on the new end_date (the unique key includes end_date)."""
    if new_end == policy.end_date and policy.is_estimated == still_estimated:
        return
    skip_pending_reminders(db, policy, f"end_date changed {policy.end_date} -> {new_end}")
    policy.end_date = new_end
    policy.is_estimated = still_estimated


def create_successor(db: Session, policy: Policy, *, estimated: bool, carry_insurer: bool,
                     start: dt.date | None = None, end: dt.date | None = None, **fields) -> Policy:
    nxt = Policy(
        vehicle_id=policy.vehicle_id, kind=policy.kind, tier=fields.pop("tier", None) or policy.tier,
        insurer=fields.pop("insurer", None) or (policy.insurer if carry_insurer else None),
        start_date=start or policy.end_date, end_date=end or add_years(policy.end_date, 1),
        is_estimated=estimated, status=PolicyStatus.active, **fields,
    )
    db.add(nxt)
    db.flush()
    return nxt


def renew_policy(db: Session, policy: Policy, data: RenewIn, actor: str) -> Policy:
    if policy.status != PolicyStatus.active:
        raise ValueError("ต่ออายุได้เฉพาะกรมธรรม์ที่ยัง active")
    policy.status = PolicyStatus.renewed
    skip_pending_reminders(db, policy, "renewed")
    nxt = create_successor(
        db, policy, carry_insurer=True,
        estimated=policy.is_estimated and data.end_date is None,
        start=data.start_date, end=data.end_date,
        insurer=data.insurer, tier=data.tier, policy_no=data.policy_no,
        premium=data.premium, commission=data.commission,
    )
    db.add(Interaction(customer_id=policy.vehicle.customer_id, policy_id=nxt.id, type="renewed",
                       body=f"ต่ออายุ {policy.kind.value} ถึง {nxt.end_date}", actor=actor))
    return nxt


def mark_lost(db: Session, policy: Policy, reason: str, actor: str) -> Policy:
    """Customer renewed elsewhere. Keep a next-year estimate so we get another shot."""
    if policy.status != PolicyStatus.active:
        raise ValueError("ปิดได้เฉพาะกรมธรรม์ที่ยัง active")
    policy.status = PolicyStatus.lost
    skip_pending_reminders(db, policy, f"lost: {reason}")
    db.add(Interaction(customer_id=policy.vehicle.customer_id, policy_id=policy.id, type="lost",
                       body=reason, actor=actor))
    return create_successor(db, policy, estimated=True, carry_insurer=False)


def rollover_lapsed(db: Session, today: dt.date, grace_days: int) -> list[Policy]:
    """Active policies past end_date + grace with no outcome recorded -> lapsed, and a
    next-year estimate is opened so the customer is still reminded next year."""
    cutoff = today - dt.timedelta(days=grace_days)
    stale = db.scalars(select(Policy).where(
        Policy.status == PolicyStatus.active, Policy.end_date < cutoff)).all()
    created = []
    for p in stale:
        p.status = PolicyStatus.lapsed
        skip_pending_reminders(db, p, "lapsed")
        end = add_years(p.end_date, 1)
        while end < today:
            end = add_years(end, 1)
        created.append(create_successor(db, p, estimated=True, carry_insurer=True,
                                        start=None, end=end))
    return created
