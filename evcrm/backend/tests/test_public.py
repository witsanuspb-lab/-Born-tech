from conftest import TODAY
from evcrm.api import public
from evcrm.models import Consent, Customer, Interaction, LeadRaw
from evcrm.seed import seed

LEAD = {"kind": "test_drive", "full_name": "นภา", "phone": "+66 81 555 1234", "model": "ZEEKR 009",
        "preferred_date": "2026-12-05", "consent_contact": True, "consent_marketing": True}


def setup_function():
    public._hits.clear()


def test_catalog_lists_active_models_only(client, db):
    seed(db, today=TODAY)
    rows = client.get("/public/vehicles").json()
    assert [r["variant"] for r in rows if r["model"] == "ZEEKR 009"] == \
        ["7-Seater Standard FWD", "7-Seater Premium AWD", "6-Seater Flagship AWD"]
    assert {"ZEEKR 009", "ZEEKR X", "ZEEKR 7X"} <= {r["model"] for r in rows}
    assert rows[0]["brand"] == "ZEEKR" and rows[0]["range_km"] == 712 and rows[0]["price"] is None
    assert "customer_id" not in rows[0] and "vin" not in rows[0]  # never leak sold cars


def test_lead_goes_to_leads_raw_then_promotes_with_consent(client, db):
    r = client.post("/public/leads", json=LEAD, headers={"x-forwarded-for": "9.9.9.9"})
    assert r.status_code == 201
    lead = db.query(LeadRaw).one()
    assert lead.source == "storefront" and lead.blob["phone"] == "0815551234" and lead.blob["ip"] == "9.9.9.9"
    sug = client.get("/admin/leads_raw").json()[0]["suggested"]
    assert sug["full_name"] == "นภา" and sug["phone"] == "0815551234" and sug["model"] == "ZEEKR 009"

    out = client.post(f"/admin/leads_raw/{lead.id}/promote", json={"full_name": "นภา", "phone": "0815551234"}).json()
    db.rollback()
    db.expire_all()
    c = db.get(Customer, out["customer_id"])
    consents = {(x.purpose.value, x.granted, x.channel) for x in db.query(Consent).filter_by(customer_id=c.id)}
    assert consents == {("service", True, "web"), ("marketing", True, "web")}
    assert db.query(Interaction).filter_by(customer_id=c.id, type="test_drive").count() == 1


def test_lead_validation_honeypot_and_rate_limit(client, db):
    assert client.post("/public/leads", json={**LEAD, "consent_contact": False}).status_code == 422
    assert client.post("/public/leads", json={**LEAD, "phone": "123456789x"}).status_code == 422
    assert client.post("/public/leads", json={**LEAD, "website": "http://spam"}).status_code == 201
    assert db.query(LeadRaw).count() == 0
    codes = [client.post("/public/leads", json=LEAD).status_code for _ in range(6)]
    assert codes == [201] * 5 + [429]


def test_client_ip_prefers_caddy_x_real_ip(client, db):
    # behind Cloudflare: a forged X-Forwarded-For comes first in the chain, X-Real-IP is what Caddy trusts
    r = client.post("/public/leads", json=LEAD,
                    headers={"x-forwarded-for": "6.6.6.6, 9.9.9.9", "x-real-ip": "9.9.9.9"})
    assert r.status_code == 201
    assert db.query(LeadRaw).one().blob["ip"] == "9.9.9.9"
