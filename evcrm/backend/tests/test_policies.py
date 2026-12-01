import datetime as dt

import pytest

from conftest import TODAY
from evcrm.models import Customer, Policy, PolicyKind, PolicyStatus, Vehicle
from evcrm.services.policies import (
    ensure_estimated_policies,
    next_anniversary,
    rollover_lapsed,
)


@pytest.mark.parametrize("registered,expected", [
    (dt.date(2024, 12, 15), dt.date(2026, 12, 15)),   # this year's anniversary still ahead
    (dt.date(2024, 3, 15), dt.date(2027, 3, 15)),     # this year's passed -> roll forward
    (dt.date(2023, 11, 28), dt.date(2026, 11, 28)),   # today counts as due
    (dt.date(2026, 11, 28), dt.date(2027, 11, 28)),   # registered today -> first renewal next year
    (dt.date(2024, 2, 29), dt.date(2027, 2, 28)),     # leap day
    (dt.date(2019, 6, 1), dt.date(2027, 6, 1)),       # many years back
])
def test_next_anniversary_rolls_forward(registered, expected):
    assert next_anniversary(registered, TODAY) == expected


def _vehicle(db, registered_on):
    c = Customer(full_name="ทดสอบ", phone="0800000000")
    db.add(c)
    db.flush()
    v = Vehicle(customer_id=c.id, model="Atto 3", registered_on=registered_on)
    db.add(v)
    db.flush()
    return v


def test_estimates_created_only_when_missing(db):
    v = _vehicle(db, dt.date(2024, 3, 15))
    db.add(Policy(vehicle_id=v.id, kind=PolicyKind.prb, end_date=dt.date(2027, 1, 1)))
    db.flush()
    created = ensure_estimated_policies(db, v, TODAY)
    assert [(p.kind, p.end_date, p.is_estimated) for p in created] == [
        (PolicyKind.tax, dt.date(2027, 3, 15), True)]
    assert ensure_estimated_policies(db, v, TODAY) == []  # idempotent
    assert ensure_estimated_policies(db, _vehicle(db, None), TODAY) == []


def test_rollover_lapsed_opens_next_estimate(db):
    v = _vehicle(db, dt.date(2024, 9, 1))
    old = Policy(vehicle_id=v.id, kind=PolicyKind.tax, end_date=dt.date(2026, 9, 1), insurer="X")
    recent = Policy(vehicle_id=v.id, kind=PolicyKind.prb, end_date=dt.date(2026, 11, 20))
    db.add_all([old, recent])
    db.flush()
    created = rollover_lapsed(db, TODAY, grace_days=30)
    assert old.status == PolicyStatus.lapsed and recent.status == PolicyStatus.active
    assert len(created) == 1
    assert created[0].end_date == dt.date(2027, 9, 1) and created[0].is_estimated


def test_admin_flow_expiring_renew_lost(client, db, monkeypatch):
    monkeypatch.setattr("evcrm.api.admin.local_today", lambda: TODAY)
    monkeypatch.setattr("evcrm.services.policies.local_today", lambda: TODAY)
    c = client.post("/admin/customers", json={"full_name": "ก", "phone": "081-111-1111"}).json()
    v = client.post("/admin/vehicles", json={"customer_id": c["id"], "model": "Seal",
                                              "plate": "1กก 1", "registered_on": "2024-12-10"}).json()
    pols = client.get(f"/admin/policies?vehicle_id={v['id']}").json()
    assert {p["kind"] for p in pols} == {"prb", "tax"} and all(p["is_estimated"] for p in pols)

    vol = client.post("/admin/policies", json={
        "vehicle_id": v["id"], "kind": "voluntary", "tier": "t1", "insurer": "วิริยะ",
        "end_date": "2027-01-20", "premium": 25000, "commission": 3750}).json()

    rows = client.get("/admin/expiring?days=60").json()
    assert [r["bucket"] for r in rows] == ["D-14", "D-14", "D-60"]
    assert rows[0]["days_left"] == 12 and rows[0]["phone"] == "0811111111"

    # inline date edit confirms the date
    prb = next(p for p in pols if p["kind"] == "prb")
    r = client.patch(f"/admin/policies/{prb['id']}", json={"end_date": "2026-12-20"}).json()
    assert r["is_estimated"] is False and r["end_date"] == "2026-12-20"

    nxt = client.post(f"/admin/policies/{vol['id']}/renew", json={"premium": 26000}).json()
    assert nxt["insurer"] == "วิริยะ" and nxt["end_date"] == "2028-01-20" and nxt["status"] == "active"
    assert client.get(f"/admin/policies/{vol['id']}").json()["status"] == "renewed"
    assert client.post(f"/admin/policies/{vol['id']}/renew", json={}).status_code == 409

    tax = next(p for p in pols if p["kind"] == "tax")
    nxt = client.post(f"/admin/policies/{tax['id']}/lost", json={"reason": "ต่อที่ขนส่งเอง"}).json()
    assert nxt["is_estimated"] and nxt["end_date"] == "2027-12-10"
    detail = client.get(f"/admin/customers/{c['id']}").json()
    assert any(i["type"] == "lost" and i["body"] == "ต่อที่ขนส่งเอง" for i in detail["interactions"])

    # correcting registration date moves still-estimated policies
    client.patch(f"/admin/vehicles/{v['id']}", json={"registered_on": "2025-01-05"})
    tax_now = [p for p in client.get(f"/admin/policies?vehicle_id={v['id']}&status=active").json()
               if p["kind"] == "tax"]
    assert [p["end_date"] for p in tax_now] == ["2027-01-05"]


def test_stats(client, db):
    from evcrm.seed import seed
    from evcrm.services.stats import compute_stats
    seed(db, today=TODAY)
    s = compute_stats(db, TODAY)
    assert s["renewal_rate"] is None and s["active_policies"] == 15
    assert client.get("/admin/stats").status_code == 200
