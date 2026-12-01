from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .models import ConsentPurpose, CustomerStage, PolicyKind, PolicyStatus, PolicyTier


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- leads_raw ----------
class ImportIn(BaseModel):
    text: str
    source: str | None = "paste"


class LeadRawOut(ORM):
    id: int
    blob: dict[str, Any]
    source: str | None
    imported_at: dt.datetime | None
    processed: bool
    suggested: dict[str, Any] = {}


class VehicleIn(BaseModel):
    model: str | None = None
    variant: str | None = None
    color: str | None = None
    vin: str | None = None
    plate: str | None = None
    registered_on: dt.date | None = None
    delivered_on: dt.date | None = None
    price: Decimal | None = None
    battery_warranty_until: dt.date | None = None


class PolicyIn(BaseModel):
    kind: PolicyKind
    end_date: dt.date
    tier: PolicyTier | None = None
    insurer: str | None = None
    policy_no: str | None = None
    start_date: dt.date | None = None
    premium: Decimal | None = None
    commission: Decimal | None = None
    is_estimated: bool = False


class PromoteIn(BaseModel):
    full_name: str = Field(min_length=1)
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    note: str | None = None
    merge_customer_id: int | None = None
    vehicle: VehicleIn | None = None
    policies: list[PolicyIn] = []
    stage: CustomerStage | None = None  # None: storefront lead -> new, has a car -> existing, else new


class PromoteOut(BaseModel):
    customer_id: int
    vehicle_id: int | None
    policy_ids: list[int]
    merged: bool


# ---------- customers / vehicles / policies ----------
class CustomerIn(BaseModel):
    full_name: str = Field(min_length=1)
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    note: str | None = None
    stage: CustomerStage = CustomerStage.new


class CustomerPatch(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    note: str | None = None
    stage: CustomerStage | None = None


class CustomerOut(ORM):
    id: int
    full_name: str
    phone: str | None
    email: str | None
    line_user_id: str | None
    address: str | None
    note: str | None
    stage: CustomerStage
    created_at: dt.datetime | None


class VehicleCreate(VehicleIn):
    customer_id: int


class VehicleOut(ORM, VehicleIn):
    id: int
    customer_id: int


class PolicyCreate(PolicyIn):
    vehicle_id: int


class PolicyPatch(BaseModel):
    tier: PolicyTier | None = None
    insurer: str | None = None
    policy_no: str | None = None
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    premium: Decimal | None = None
    commission: Decimal | None = None
    is_estimated: bool | None = None
    status: PolicyStatus | None = None


class PolicyOut(ORM, PolicyIn):
    id: int
    vehicle_id: int
    status: PolicyStatus


class RenewIn(BaseModel):
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    insurer: str | None = None
    policy_no: str | None = None
    tier: PolicyTier | None = None
    premium: Decimal | None = None
    commission: Decimal | None = None


class LostIn(BaseModel):
    reason: str = Field(min_length=1)


class ConsentIn(BaseModel):
    purpose: ConsentPurpose
    granted: bool


class StageIn(BaseModel):
    stage: CustomerStage
    note: str | None = Field(None, max_length=500)  # e.g. "จอง ZEEKR 009 มัดจำ 50,000"
