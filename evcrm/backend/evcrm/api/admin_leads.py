from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import LeadRaw
from ..schemas import ImportIn, LeadRawOut, PromoteIn, PromoteOut
from ..services.importer import parse_paste, suggest
from ..services.promote import PromoteError, promote_lead
from .deps import require_admin

router = APIRouter(prefix="/admin/leads_raw", tags=["admin: import"])


VEHICLE_FIELDS = {"model", "variant", "color", "vin", "plate", "registered_on", "delivered_on", "price",
                  "insurer", "policy_no", "voluntary_end", "prb_end", "tax_end"}


def _out(lead: LeadRaw) -> LeadRawOut:
    out = LeadRawOut.model_validate(lead)
    suggested = suggest(lead.blob or {})
    if lead.source == "storefront":
        # "รุ่นที่สนใจ" on the web form is interest, not a car the person owns: never pre-fill
        # the vehicle fields (promote would create a car and estimate insurance dates for it).
        suggested = {k: v for k, v in suggested.items() if k not in VEHICLE_FIELDS}
    out.suggested = suggested
    return out


@router.post("/import")
def import_paste(body: ImportIn, db: Session = Depends(get_db), actor: str = Depends(require_admin)):
    """Paste rows straight from a spreadsheet. Never rejects a row."""
    blobs = parse_paste(body.text)
    for blob in blobs:
        db.add(LeadRaw(blob=blob, source=body.source or "paste"))
    db.commit()
    return {"imported": len(blobs)}


@router.get("", response_model=list[LeadRawOut])
def list_leads(processed: bool = False, limit: int = 200, db: Session = Depends(get_db),
               _: str = Depends(require_admin)):
    rows = db.scalars(select(LeadRaw).where(LeadRaw.processed == processed)
                      .order_by(LeadRaw.id).limit(min(limit, 1000)))
    return [_out(r) for r in rows]


@router.get("/{lead_id}", response_model=LeadRawOut)
def get_lead(lead_id: int, db: Session = Depends(get_db), _: str = Depends(require_admin)):
    lead = db.get(LeadRaw, lead_id)
    if not lead:
        raise HTTPException(404, "not found")
    return _out(lead)


@router.post("/{lead_id}/promote", response_model=PromoteOut)
def promote(lead_id: int, body: PromoteIn, db: Session = Depends(get_db),
            actor: str = Depends(require_admin)):
    lead = db.get(LeadRaw, lead_id)
    if not lead:
        raise HTTPException(404, "not found")
    try:
        return promote_lead(db, lead, body, actor)
    except PromoteError as e:
        db.rollback()
        raise HTTPException(e.status, e.detail) from e


@router.post("/{lead_id}/discard")
def discard(lead_id: int, db: Session = Depends(get_db), _: str = Depends(require_admin)):
    """Mark junk / duplicate rows as processed without creating anything."""
    lead = db.get(LeadRaw, lead_id)
    if not lead:
        raise HTTPException(404, "not found")
    lead.processed = True
    db.commit()
    return {"ok": True}
