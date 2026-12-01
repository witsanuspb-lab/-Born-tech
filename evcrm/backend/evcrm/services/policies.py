"""Policy rules. Filled in by build step 3 (estimated dates, renew, lost)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Policy, Vehicle


def ensure_estimated_policies(db: Session, vehicle: Vehicle) -> list[Policy]:
    return []
