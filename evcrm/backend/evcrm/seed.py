"""Demo data so the admin screens have something to show.

    python -m evcrm.seed           # insert demo rows (skips if customers exist)
    python -m evcrm.seed --force   # insert even if data exists
"""
from __future__ import annotations

import argparse
import datetime as dt
from decimal import Decimal

from sqlalchemy import func, select

from .db import SessionLocal
from .models import (
    CatalogModel,
    Consent,
    ConsentPurpose,
    Customer,
    LeadRaw,
    Policy,
    PolicyKind,
    PolicyTier,
    Vehicle,
)
from .timeutil import add_years, local_today


def seed(db, today: dt.date | None = None) -> None:
    today = today or local_today()

    def days(n: int) -> dt.date:
        return today + dt.timedelta(days=n)

    rows = [
        # name, phone, line, model, plate, voluntary end offset, marketing consent
        ("สมชาย ใจดี", "0812345678", None, "Atto 3", "1กข 1234 กทม", 12, True),
        ("วิภาวรรณ ศรีสุข", "0898765432", None, "Dolphin", "2ขค 5678 กทม", 28, False),
        ("ธนากร มีชัย", "0861112222", None, "Seal", "3คง 9012 นนทบุรี", 55, True),
        ("ปิยะนุช วงศ์ทอง", "0853334444", None, "Atto 3", "4งจ 3456 กทม", 5, True),
        ("อนุชา แก้วมณี", "0845556666", None, "Dolphin", "5จฉ 7890 ปทุมธานี", -3, True),
    ]
    for i, (name, phone, line_id, model, plate, vol_days, mkt) in enumerate(rows):
        c = Customer(full_name=name, phone=phone, line_user_id=line_id, email=f"demo{i}@example.com")
        db.add(c)
        db.flush()
        db.add(Consent(customer_id=c.id, purpose=ConsentPurpose.service, granted=True,
                       text_version="seed", channel="seed"))
        db.add(Consent(customer_id=c.id, purpose=ConsentPurpose.marketing, granted=mkt,
                       text_version="seed", channel="seed"))
        vol_end = days(vol_days)
        registered = add_years(vol_end, -1)
        v = Vehicle(customer_id=c.id, model=model, variant="Extended", color="ขาว", plate=plate,
                    registered_on=registered, delivered_on=registered, price=Decimal("1099900"),
                    battery_warranty_until=add_years(registered, 8))
        db.add(v)
        db.flush()
        for kind in (PolicyKind.prb, PolicyKind.tax):
            db.add(Policy(vehicle_id=v.id, kind=kind, start_date=registered, end_date=vol_end,
                          premium=Decimal("645") if kind == PolicyKind.prb else Decimal("1200")))
        db.add(Policy(vehicle_id=v.id, kind=PolicyKind.voluntary, tier=PolicyTier.t1,
                      insurer="วิริยะประกันภัย", policy_no=f"VIR-{2025}-{1000 + i}",
                      start_date=registered, end_date=vol_end,
                      premium=Decimal("28500"), commission=Decimal("4275")))

    for i, (model, variant, price, rng, kwh, seats, blurb) in enumerate([
        ("Dolphin", "Standard", 699900, 410, 44.9, 5, "แฮทช์แบ็กไฟฟ้าขับในเมือง ชาร์จเร็ว จอดง่าย"),
        ("Atto 3", "Extended", 1099900, 480, 60.5, 5, "SUV ไฟฟ้าห้องโดยสารกว้าง เหมาะกับครอบครัว"),
        ("Seal", "AWD Performance", 1599900, 580, 82.5, 5, "ซีดานสมรรถนะสูง 0-100 ใน 3.8 วินาที"),
    ]):
        db.add(CatalogModel(model=model, variant=variant, price=Decimal(price), range_km=rng,
                            battery_kwh=Decimal(str(kwh)), seats=seats, blurb=blurb, sort=i))

    db.add(LeadRaw(source="seed", blob={"ชื่อ": "คุณเอ", "เบอร์": "081-999-0000",
                                        "รุ่น": "Atto 3", "วันจดทะเบียน": "15/03/2567"}))
    db.add(LeadRaw(source="seed", blob={"raw": "คุณบี 0822223333 Dolphin ทะเบียน 6ฉช 1111"}))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        if not args.force and db.scalar(select(func.count(Customer.id))):
            print("customers already exist; use --force to add demo data anyway")
            return
        seed(db)
        print("seeded demo data")


if __name__ == "__main__":
    main()
