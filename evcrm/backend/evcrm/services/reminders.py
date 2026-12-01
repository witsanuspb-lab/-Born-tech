"""Reminder engine: compute offsets, materialize due rows, send through a Notifier.

Idempotency: reminders are unique on (policy_id, offset_days, end_date), so a
rerun of the same day finds the rows already there and sends nothing twice.
"""
from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..models import (
    Consent,
    ConsentPurpose,
    Customer,
    Policy,
    PolicyKind,
    PolicyStatus,
    Reminder,
    ReminderChannel,
    ReminderStatus,
    Vehicle,
    purpose_for_kind,
)
from ..settings import Settings
from ..timeutil import utcnow
from .messages import ReminderContent, build_reminder

log = logging.getLogger("evcrm.reminders")

COMPULSORY = {PolicyKind.prb, PolicyKind.tax}


# ------------------------------------------------------------------ offsets
def offsets_for(kind: PolicyKind, settings: Settings) -> list[int]:
    return settings.offsets_compulsory if kind in COMPULSORY else settings.offsets


def schedule_dates(end_date: dt.date, offsets: list[int]) -> dict[int, dt.date]:
    """offset_days -> date the reminder goes out (end_date + offset)."""
    return {o: end_date + dt.timedelta(days=o) for o in offsets}


def due_offsets(end_date: dt.date, offsets: list[int], today: dt.date) -> list[int]:
    """Offsets whose send date is today or earlier, oldest first."""
    return [o for o, d in sorted(schedule_dates(end_date, offsets).items()) if d <= today]


# ------------------------------------------------------------------ materialize
def materialize(db: Session, today: dt.date, settings: Settings) -> list[Reminder]:
    """Create reminder rows that have come due.

    Only the most recent due offset is created as `pending`. Older offsets that
    were never created (policy entered late, worker was down) are recorded as
    `skipped` so the customer never gets a burst of stale messages.
    """
    all_offsets = settings.offsets + settings.offsets_compulsory
    lo = today - dt.timedelta(days=max(max(all_offsets), 0))
    hi = today - dt.timedelta(days=min(min(all_offsets), 0))
    policies = db.scalars(select(Policy).where(
        Policy.status == PolicyStatus.active, Policy.end_date >= lo, Policy.end_date <= hi)).all()

    created: list[Reminder] = []
    for p in policies:
        due = due_offsets(p.end_date, offsets_for(p.kind, settings), today)
        if not due:
            continue
        existing = set(db.scalars(select(Reminder.offset_days).where(
            Reminder.policy_id == p.id, Reminder.end_date == p.end_date)))
        latest = due[-1]
        for o in due:
            if o in existing:
                continue
            r = Reminder(
                policy_id=p.id, offset_days=o, end_date=p.end_date, purpose=purpose_for_kind(p.kind),
                scheduled_for=p.end_date + dt.timedelta(days=o),
                status=ReminderStatus.pending if o == latest else ReminderStatus.skipped,
                error=None if o == latest else "superseded: missed window",
            )
            try:
                with db.begin_nested():  # unique key guards against a concurrent run
                    db.add(r)
            except IntegrityError:
                continue
            created.append(r)
    return created


# ------------------------------------------------------------------ consent
def latest_consent(db: Session, customer_id: int, purpose: ConsentPurpose) -> bool | None:
    row = db.scalar(select(Consent).where(Consent.customer_id == customer_id, Consent.purpose == purpose)
                    .order_by(Consent.granted_at.desc(), Consent.id.desc()).limit(1))
    return None if row is None else row.granted


def consent_block_reason(db: Session, customer_id: int, purpose: ConsentPurpose) -> str | None:
    """Marketing needs an explicit grant. Service notices go out unless explicitly refused."""
    granted = latest_consent(db, customer_id, purpose)
    if purpose == ConsentPurpose.marketing and granted is not True:
        return "no marketing consent" if granted is None else "marketing consent withdrawn"
    if purpose == ConsentPurpose.service and granted is False:
        return "service consent withdrawn"
    return None


# ------------------------------------------------------------------ sending
class SendError(Exception):
    """Provider rejected or failed the message. `quota_exhausted` stops further LINE pushes."""

    def __init__(self, msg: str, quota_exhausted: bool = False):
        super().__init__(msg)
        self.quota_exhausted = quota_exhausted


@dataclass
class SendResult:
    channel: ReminderChannel
    provider_msg_id: str | None = None


class Notifier(Protocol):
    def channels_for(self, customer: Customer) -> list[ReminderChannel]: ...
    def send(self, channel: ReminderChannel, reminder: Reminder, content: ReminderContent) -> SendResult: ...


class DryRunNotifier:
    """Logs what would be sent. Picks channels as if every provider were configured."""

    def __init__(self) -> None:
        self.sent: list[tuple[ReminderChannel, int, str]] = []

    def channels_for(self, customer: Customer) -> list[ReminderChannel]:
        out = []
        if customer.line_user_id:
            out.append(ReminderChannel.line)
        if customer.email:
            out.append(ReminderChannel.email)
        return out

    def send(self, channel, reminder, content):
        self.sent.append((channel, reminder.id, content.body))
        log.info("[dry-run] %s -> reminder #%s policy #%s offset %+d\n%s",
                 channel.value, reminder.id, reminder.policy_id, reminder.offset_days, content.body)
        return SendResult(channel=channel, provider_msg_id="dry-run")


@dataclass
class RunSummary:
    created: int = 0
    sent: int = 0
    failed: int = 0
    skipped: int = 0
    lapsed: int = 0
    details: list[str] = field(default_factory=list)


def send_due(db: Session, today: dt.date, notifier: Notifier, summary: RunSummary,
             commit_each: bool = True) -> None:
    pending = db.scalars(
        select(Reminder).where(Reminder.status == ReminderStatus.pending, Reminder.scheduled_for <= today)
        .options(joinedload(Reminder.policy).joinedload(Policy.vehicle).joinedload(Vehicle.customer))
        .order_by(Reminder.policy_id, Reminder.scheduled_for.desc())
        .with_for_update(skip_locked=True, of=Reminder)
    ).unique().all()

    seen_policy: set[int] = set()
    line_blocked = False
    for r in pending:
        p = r.policy
        customer = p.vehicle.customer

        def skip(reason: str) -> None:
            r.status, r.error = ReminderStatus.skipped, reason
            summary.skipped += 1
            summary.details.append(f"skip #{r.id} policy {p.id} {r.offset_days:+d}: {reason}")

        if r.policy_id in seen_policy:
            skip("superseded by newer reminder")
        elif p.status != PolicyStatus.active:
            skip(f"policy {p.status.value}")
        elif p.end_date != r.end_date:
            skip("end_date changed")
        elif reason := consent_block_reason(db, customer.id, r.purpose):
            skip(reason)
        else:
            channels = [c for c in notifier.channels_for(customer)
                        if not (line_blocked and c == ReminderChannel.line)]
            if not channels:
                skip("no contact channel")
            else:
                content = build_reminder(p, r.offset_days)
                errors = []
                for ch in channels:  # LINE first, email as fallback
                    try:
                        res = notifier.send(ch, r, content)
                    except SendError as e:
                        errors.append(f"{ch.value}: {e}")
                        line_blocked = line_blocked or (ch == ReminderChannel.line and e.quota_exhausted)
                        continue
                    r.status, r.channel, r.provider_msg_id = ReminderStatus.sent, res.channel, res.provider_msg_id
                    r.sent_at, r.error = utcnow(), "; ".join(errors) or None
                    summary.sent += 1
                    summary.details.append(f"sent #{r.id} policy {p.id} {r.offset_days:+d} via {ch.value}")
                    break
                else:
                    r.status, r.error, r.channel = ReminderStatus.failed, "; ".join(errors), channels[0]
                    summary.failed += 1
                    summary.details.append(f"FAIL #{r.id} policy {p.id}: {r.error}")
        seen_policy.add(r.policy_id)
        if commit_each:
            db.commit()  # a crash after this point never re-sends this reminder
