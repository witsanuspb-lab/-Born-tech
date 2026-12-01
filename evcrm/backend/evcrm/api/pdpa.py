from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Customer
from ..services.pdpa import erase_customer, export_customer
from ..timeutil import local_today
from .deps import require_admin

router = APIRouter(prefix="/admin/pdpa", tags=["admin: pdpa"])


@router.get("/export/{customer_id}")
def export(customer_id: int, db: Session = Depends(get_db), _: str = Depends(require_admin)):
    """Everything held about one person, as a downloadable JSON file."""
    c = db.get(Customer, customer_id)
    if c is None:
        raise HTTPException(404, "not found")
    data = export_customer(db, c)
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition":
                             f'attachment; filename="pdpa-customer-{customer_id}-{local_today()}.json"'})


@router.delete("/{customer_id}")
def erase(customer_id: int, mode: str = Query("anonymize", pattern="^(anonymize|hard)$"),
          db: Session = Depends(get_db), actor: str = Depends(require_admin)):
    c = db.get(Customer, customer_id)
    if c is None:
        raise HTTPException(404, "not found")
    result = erase_customer(db, c, mode, actor)
    db.commit()
    return result
