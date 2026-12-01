"""ORM models. One customer : many vehicles : many policies.

Policy dates live ONLY on `policies` -- never on `vehicles`.
"""
from __future__ import annotations

import datetime as dt
import enum
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _enum(py_enum: type[enum.Enum], name: str) -> Enum:
    return Enum(py_enum, name=name, values_callable=lambda e: [m.value for m in e])


class ConsentPurpose(str, enum.Enum):
    service = "service"
    marketing = "marketing"


class PolicyKind(str, enum.Enum):
    prb = "prb"              # พ.ร.บ. compulsory third-party insurance
    tax = "tax"              # annual vehicle tax
    voluntary = "voluntary"  # ประกันภาคสมัครใจ
    battery = "battery"
    charger = "charger"


class PolicyTier(str, enum.Enum):
    t1 = "t1"
    t2plus = "t2plus"
    t3 = "t3"


class PolicyStatus(str, enum.Enum):
    active = "active"
    renewed = "renewed"
    lapsed = "lapsed"
    lost = "lost"


class ReminderChannel(str, enum.Enum):
    line = "line"
    email = "email"
    sms = "sms"


class ReminderStatus(str, enum.Enum):
    pending = "pending"
    sent = "sent"
    failed = "failed"
    skipped = "skipped"


# prb/tax are legal obligations -> service notices (no marketing consent needed).
# The rest sell an optional product -> marketing (needs marketing consent).
SERVICE_KINDS = {PolicyKind.prb, PolicyKind.tax}


def purpose_for_kind(kind: PolicyKind) -> ConsentPurpose:
    return ConsentPurpose.service if kind in SERVICE_KINDS else ConsentPurpose.marketing


class CustomerStage(str, enum.Enum):
    new = "new"            # ลูกค้าใหม่: สนใจ / ขอทดลองขับ / สอบถาม
    booked = "booked"      # ลูกค้าจอง: จองรถแล้ว รอรับรถ
    existing = "existing"  # ลูกค้าเก่า: มีรถแล้ว (ดูแลต่อประกัน / เข้าศูนย์)


class LeadRaw(Base):
    """Staging for messy legacy data: text only, no validation, never blocks import."""

    __tablename__ = "leads_raw"
    id: Mapped[int] = mapped_column(primary_key=True)
    blob: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    source: Mapped[str | None] = mapped_column(Text)
    imported_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(32), index=True)
    email: Mapped[str | None] = mapped_column(Text)
    line_user_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    address: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    stage: Mapped[CustomerStage] = mapped_column(
        _enum(CustomerStage, "customer_stage"), default=CustomerStage.new,
        server_default=CustomerStage.new.value, index=True,
    )
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    vehicles: Mapped[list[Vehicle]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    consents: Mapped[list[Consent]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    interactions: Mapped[list[Interaction]] = relationship(back_populates="customer", cascade="all, delete-orphan")


class Consent(Base):
    """Append-only consent log; the latest row per (customer, purpose) wins."""

    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[ConsentPurpose] = mapped_column(_enum(ConsentPurpose, "consent_purpose"))
    granted: Mapped[bool] = mapped_column(Boolean)
    text_version: Mapped[str] = mapped_column(String(64))
    granted_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ip: Mapped[str | None] = mapped_column(String(64))
    channel: Mapped[str | None] = mapped_column(String(32))

    customer: Mapped[Customer] = relationship(back_populates="consents")


class Vehicle(Base):
    __tablename__ = "vehicles"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    model: Mapped[str | None] = mapped_column(Text)
    variant: Mapped[str | None] = mapped_column(Text)
    color: Mapped[str | None] = mapped_column(Text)
    vin: Mapped[str | None] = mapped_column(String(32), unique=True)
    plate: Mapped[str | None] = mapped_column(Text)
    registered_on: Mapped[dt.date | None] = mapped_column(Date)
    delivered_on: Mapped[dt.date | None] = mapped_column(Date)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    battery_warranty_until: Mapped[dt.date | None] = mapped_column(Date)

    customer: Mapped[Customer] = relationship(back_populates="vehicles")
    policies: Mapped[list[Policy]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")


class Policy(Base):
    __tablename__ = "policies"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[PolicyKind] = mapped_column(_enum(PolicyKind, "policy_kind"))
    tier: Mapped[PolicyTier | None] = mapped_column(_enum(PolicyTier, "policy_tier"))
    insurer: Mapped[str | None] = mapped_column(Text)
    policy_no: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[dt.date | None] = mapped_column(Date)
    end_date: Mapped[dt.date] = mapped_column(Date, index=True)
    premium: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    commission: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    status: Mapped[PolicyStatus] = mapped_column(
        _enum(PolicyStatus, "policy_status"), default=PolicyStatus.active,
        server_default=PolicyStatus.active.value, index=True,
    )

    vehicle: Mapped[Vehicle] = relationship(back_populates="policies")
    reminders: Mapped[list[Reminder]] = relationship(back_populates="policy", cascade="all, delete-orphan")


class Reminder(Base):
    """One row per (policy, offset, end_date). The unique key makes reruns idempotent.

    `end_date` snapshots the policy end date the reminder was computed from, so
    correcting a date or renewing produces a fresh set instead of colliding.
    """

    __tablename__ = "reminders"
    __table_args__ = (UniqueConstraint("policy_id", "offset_days", "end_date", name="uq_reminder_policy_offset_end"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policies.id", ondelete="CASCADE"), index=True)
    offset_days: Mapped[int] = mapped_column(Integer)
    end_date: Mapped[dt.date] = mapped_column(Date)
    purpose: Mapped[ConsentPurpose] = mapped_column(_enum(ConsentPurpose, "consent_purpose"))
    channel: Mapped[ReminderChannel | None] = mapped_column(_enum(ReminderChannel, "reminder_channel"))
    scheduled_for: Mapped[dt.date] = mapped_column(Date, index=True)
    sent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[ReminderStatus] = mapped_column(
        _enum(ReminderStatus, "reminder_status"), default=ReminderStatus.pending,
        server_default=ReminderStatus.pending.value, index=True,
    )
    provider_msg_id: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)

    policy: Mapped[Policy] = relationship(back_populates="reminders")


class Interaction(Base):
    __tablename__ = "interactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    policy_id: Mapped[int | None] = mapped_column(ForeignKey("policies.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(String(32))
    body: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor: Mapped[str | None] = mapped_column(String(64))

    customer: Mapped[Customer] = relationship(back_populates="interactions")


class MessageLog(Base):
    """Every outbound message. LINE pushes have counts_quota=True so the OA's
    monthly quota can be audited; replies are free and logged with False."""

    __tablename__ = "message_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    channel: Mapped[ReminderChannel] = mapped_column(_enum(ReminderChannel, "reminder_channel"))
    kind: Mapped[str] = mapped_column(String(16))  # push | reply | email | sms
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"), index=True)
    reminder_id: Mapped[int | None] = mapped_column(ForeignKey("reminders.id", ondelete="SET NULL"))
    recipient: Mapped[str | None] = mapped_column(Text)
    counts_quota: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    ok: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    provider_msg_id: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class OtpCode(Base):
    __tablename__ = "otp_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(32), index=True)
    code_hash: Mapped[str] = mapped_column(String(128))
    line_user_id: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    consumed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CatalogModel(Base):
    """Models for sale on the storefront. Separate from `vehicles`, which are customers' cars."""

    __tablename__ = "catalog_models"
    id: Mapped[int] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(Text)
    variant: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    range_km: Mapped[int | None] = mapped_column(Integer)
    battery_kwh: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))
    seats: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(Text)
    blurb: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    sort: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # manufacturer facts; rows sharing (brand, model) are trims of one model
    brand: Mapped[str | None] = mapped_column(Text)
    tagline: Mapped[str | None] = mapped_column(Text)
    power_hp: Mapped[int | None] = mapped_column(Integer)
    accel_s: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    drivetrain: Mapped[str | None] = mapped_column(Text)
    range_standard: Mapped[str | None] = mapped_column(String(16))  # NEDC / WLTP / CLTC
    wheel_in: Mapped[int | None] = mapped_column(Integer)
    brochure_url: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)  # page the specs were taken from
    # lifestyle photos [{"src": "/cars/zeekr-009/photo-1.webp", "alt": "..."}]; image_url is the cut-out
    photos: Mapped[list[dict[str, str]] | None] = mapped_column(JSONType)
