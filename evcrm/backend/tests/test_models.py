import pytest
from sqlalchemy.exc import IntegrityError

from evcrm.models import Customer, Policy, Reminder, Vehicle, purpose_for_kind, PolicyKind
from evcrm.phone import normalize_phone
from evcrm.seed import seed
from evcrm.timeutil import parse_loose_date, add_years, thai_date
import datetime as dt
from conftest import TODAY


def test_seed_builds_customer_vehicle_policy_tree(db):
    seed(db, today=TODAY)
    c = db.query(Customer).first()
    assert c.vehicles and c.vehicles[0].policies
    assert not hasattr(Vehicle, "end_date")  # dates live on policies only


def test_reminder_unique_key(db):
    seed(db, today=TODAY)
    p = db.query(Policy).first()
    for _ in range(2):
        db.add(Reminder(policy_id=p.id, offset_days=-30, end_date=p.end_date,
                        purpose=purpose_for_kind(p.kind), scheduled_for=p.end_date))
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize("raw,expected", [
    ("15/03/2567", dt.date(2024, 3, 15)),
    ("2024-03-15", dt.date(2024, 3, 15)),
    ("15-3-67", dt.date(2024, 3, 15)),
    ("15.03.24", dt.date(2024, 3, 15)),
    ("31/02/2567", None),
    ("ไม่ทราบ", None),
    ("", None),
])
def test_parse_loose_date(raw, expected):
    assert parse_loose_date(raw) == expected


def test_helpers():
    assert normalize_phone("+66 81-234-5678") == "0812345678"
    assert normalize_phone("081 234 5678") == "0812345678"
    assert add_years(dt.date(2024, 2, 29), 1) == dt.date(2025, 2, 28)
    assert thai_date(dt.date(2026, 11, 28)) == "28 พ.ย. 2569"
    assert purpose_for_kind(PolicyKind.prb).value == "service"
    assert purpose_for_kind(PolicyKind.voluntary).value == "marketing"
