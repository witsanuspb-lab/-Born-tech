import datetime as dt
import json

import httpx
import pytest

from conftest import TODAY
from evcrm.models import (
    Consent, ConsentPurpose, Customer, Interaction, LeadRaw, MessageLog, OtpCode, Policy, PolicyKind,
    PolicyStatus, Reminder, ReminderChannel, ReminderStatus, Vehicle,
)
from evcrm.services.email import EmailSender, build_email_sender
from evcrm.services.notify import ProviderNotifier
from evcrm.settings import Settings
from evcrm.worker import run


def mock_email(provider, status=200):
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(status, json={"id": "re_1"} if provider == "resend" else {"messageId": "<b-1>"})
    s = Settings(email_provider=provider, email_api_key="k", email_from="noreply@shop.test",
                 email_from_name="ร้าน", email_reply_to="sales@shop.test")
    base = {"resend": "https://api.resend.com", "brevo": "https://api.brevo.com"}[provider]
    return EmailSender(s, http=httpx.Client(base_url=base, transport=httpx.MockTransport(handler))), seen


def test_resend_payload_has_noreply_from_and_reply_to():
    sender, seen = mock_email("resend")
    assert sender.send("a@b.co", "หัวข้อ", "บรรทัด 1\n<b>2</b>") == "re_1"
    body = json.loads(seen[0].content)
    assert body["from"] == "ร้าน <noreply@shop.test>" and body["reply_to"] == "sales@shop.test"
    assert "&lt;b&gt;" in body["html"] and seen[0].headers["authorization"] == "Bearer k"


def test_brevo_payload():
    sender, seen = mock_email("brevo")
    assert sender.send("a@b.co", "s", "t") == "<b-1>"
    body = json.loads(seen[0].content)
    assert body["replyTo"] == {"email": "sales@shop.test"} and seen[0].headers["api-key"] == "k"


def test_email_disabled_without_key():
    assert build_email_sender(Settings(email_provider="resend", email_api_key="")) is None
    with pytest.raises(ValueError):
        EmailSender(Settings(email_provider="gmail", email_api_key="k"))


def make_customer(db, line=None, email="c@example.com", phone="0812345678"):
    c = Customer(full_name="สมหญิง", phone=phone, email=email, line_user_id=line, address="กทม", note="VIP")
    db.add(c)
    db.flush()
    db.add(Consent(customer_id=c.id, purpose=ConsentPurpose.marketing, granted=True, text_version="t", ip="1.1.1.1"))
    v = Vehicle(customer_id=c.id, model="Seal", plate="9กก 9999", vin=f"VIN{phone[-4:]}")
    db.add(v)
    db.flush()
    p = Policy(vehicle_id=v.id, kind=PolicyKind.voluntary, end_date=TODAY + dt.timedelta(days=7),
               premium=30000, commission=4500, policy_no="P-1")
    db.add(p)
    db.add(Interaction(customer_id=c.id, type="note", body="ชอบสีขาว"))
    db.commit()
    return c, p


def test_email_used_when_customer_has_no_line(db):
    make_customer(db)
    sender, seen = mock_email("resend")
    s = Settings(email_provider="resend", email_api_key="k")
    n = ProviderNotifier(db, s, email=sender)
    run(db, TODAY, s, n, dry_run=False)
    r = db.query(Reminder).filter_by(status=ReminderStatus.sent).one()
    assert (r.channel, r.provider_msg_id) == (ReminderChannel.email, "re_1")
    log = db.query(MessageLog).one()
    assert log.kind == "email" and log.counts_quota is False
    assert "Seal" in json.loads(seen[0].content)["text"]


def test_pdpa_export(client, db):
    c, p = make_customer(db)
    r = client.get(f"/admin/pdpa/export/{c.id}")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    data = r.json()
    assert data["customer"]["phone"] == "0812345678"
    assert data["vehicles"][0]["plate"] == "9กก 9999" and data["policies"][0]["policy_no"] == "P-1"
    assert data["consents"][0]["purpose"] == "marketing" and data["interactions"][0]["body"] == "ชอบสีขาว"


def test_pdpa_anonymize_keeps_accounting_stops_contact(client, db):
    c, p = make_customer(db, line="Uerase")
    other, _ = make_customer(db, phone="0899999999", email="o@example.com")
    db.add_all([LeadRaw(blob={"เบอร์": "081-234-5678", "ชื่อ": "สมหญิง"}, source="sheet"),
                LeadRaw(blob={"raw": "คนอื่น 0899999999"}, source="sheet"),
                OtpCode(phone="0812345678", code_hash="x", expires_at=dt.datetime.now(dt.timezone.utc)),
                MessageLog(channel=ReminderChannel.line, kind="push", customer_id=c.id, recipient="Uerase")])
    db.commit()

    r = client.delete(f"/admin/pdpa/{c.id}").json()
    assert r == {"mode": "anonymize", "customer_id": c.id, "leads_deleted": 1}
    db.rollback()
    db.expire_all()
    c = db.get(Customer, c.id)
    assert (c.full_name.startswith("[ลบ"), c.phone, c.email, c.line_user_id, c.address, c.note) == \
        (True, None, None, None, None, None)
    v = c.vehicles[0]
    assert v.plate is None and v.vin == "VIN5678"                       # vehicle record kept for accounting
    pol = v.policies[0]
    assert pol.status == PolicyStatus.lapsed and float(pol.commission) == 4500 and pol.policy_no is None
    assert [i.type for i in c.interactions] == ["pdpa_erased"]
    assert db.query(LeadRaw).count() == 1 and db.query(OtpCode).count() == 0
    assert db.query(MessageLog).one().recipient is None
    assert all(x.ip is None for x in c.consents)
    # worker never contacts them again
    summary = run(db, TODAY, Settings(), ProviderNotifier(db, Settings(), email=None), dry_run=False)
    assert summary.sent == 0 and db.query(Reminder).join(Policy).join(Vehicle).filter(
        Vehicle.customer_id == c.id).count() == 0
    assert db.get(Customer, other.id).phone == "0899999999"


def test_pdpa_hard_delete(client, db):
    c, _ = make_customer(db)
    cid = c.id
    db.add(MessageLog(channel=ReminderChannel.email, kind="email", customer_id=cid, recipient="c@example.com"))
    db.commit()
    assert client.delete(f"/admin/pdpa/{cid}?mode=hard").status_code == 200
    db.rollback()
    db.expire_all()
    assert db.query(Customer).count() == 0 and db.query(Policy).count() == 0 and db.query(Consent).count() == 0
    m = db.query(MessageLog).one()
    assert m.customer_id is None and m.recipient is None
    assert client.delete(f"/admin/pdpa/{cid}").status_code == 404
    assert client.delete("/admin/pdpa/1?mode=wipe").status_code == 422
