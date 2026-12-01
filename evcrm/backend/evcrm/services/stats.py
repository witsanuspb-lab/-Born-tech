"""Numbers for /admin/stats."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Policy, PolicyStatus
from ..timeutil import local_today


def compute_stats(db: Session, today: dt.date | None = None) -> dict:
    today = today or local_today()
    year_ago = today - dt.timedelta(days=365)
    month_start = today.replace(day=1)
    year_start = today.replace(month=1, day=1)

    # renewal rate over policies whose term ended in the last 12 months and have an outcome
    outcomes = dict(db.execute(
        select(Policy.status, func.count(Policy.id))
        .where(Policy.end_date >= year_ago, Policy.end_date <= today,
               Policy.status.in_([PolicyStatus.renewed, PolicyStatus.lost, PolicyStatus.lapsed]))
        .group_by(Policy.status)).all())
    renewed = outcomes.get(PolicyStatus.renewed, 0)
    closed = sum(outcomes.values())

    def commission_since(start: dt.date) -> float:
        total = db.scalar(select(func.coalesce(func.sum(Policy.commission), 0))
                          .where(Policy.start_date >= start, Policy.start_date <= today))
        return float(total or Decimal(0))

    return {
        "today": today.isoformat(),
        "renewal_rate": round(renewed / closed, 4) if closed else None,
        "renewed_12m": renewed,
        "lost_12m": outcomes.get(PolicyStatus.lost, 0),
        "lapsed_12m": outcomes.get(PolicyStatus.lapsed, 0),
        "commission_booked_month": commission_since(month_start),
        "commission_booked_ytd": commission_since(year_start),
        "active_policies": db.scalar(select(func.count(Policy.id)).where(Policy.status == PolicyStatus.active)),
        "estimated_policies": db.scalar(select(func.count(Policy.id)).where(
            Policy.status == PolicyStatus.active, Policy.is_estimated.is_(True))),
    }
