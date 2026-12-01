"""LINE webhook signature, webhook flows, LIFF registration, push + quota accounting.
LINE is faked with httpx.MockTransport -- nothing leaves the machine."""
import base64
import datetime as dt
import hashlib
import hmac
import json

import httpx
import pytest

from conftest import TODAY
from evcrm.models import (
    Consent, Customer, Interaction, MessageLog, Policy, PolicyKind, Reminder, ReminderChannel,
    ReminderStatus, Vehicle,
)
from evcrm.services.line import LineClient, verify_signature
from evcrm.services.notify import ProviderNotifier, line_quota_used
from evcrm.settings import Settings
from evcrm.worker import run

SECRET = "test-channel-secret"


def sign(body: bytes, secret: str = SECRET) -> str:
    return base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()


class FakeLine:
    """Records every request LINE would receive."""

    def __init__(self, push_status=200, push_body=None):
        self.requests: list[httpx.Request] = []
        self.push_status, self.push_body = push_status, push_body or {"sentMessages": [{"id": "m-1"}]}

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path == "/v2/bot/message/push":
            return httpx.Response(self.push_status, json=self.push_body)
        if path == "/v2/bot/message/reply":
            return httpx.Response(200, json={})
        if path == "/oauth2/v2.1/verify":
            tok = dict(x.split("=") for x in request.content.decode().split("&"))["id_token"]
            return httpx.Response(200, json={"sub": tok}) if tok.startswith("U") else httpx.Response(400, json={})
        return httpx.Response(404)

    def client(self, settings) -> LineClient:
        return LineClient(settings, http=httpx.Client(base_url="https://api.line.me",
                                                      transport=httpx.MockTransport(self.handler)))

    def bodies(self, path):
        return [json.loads(r.content) for r in self.requests if r.url.path == path]


@pytest.fixture
def line_settings(monkeypatch):
    from evcrm.settings import get_settings
    for k, v in {"LINE_CHANNEL_SECRET": SECRET, "LINE_CHANNEL_ACCESS_TOKEN": "tok",
                 "LINE_LOGIN_CHANNEL_ID": "123", "LINE_LIFF_ID": "123-abc", "LINE_MONTHLY_QUOTA": "300"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


@pytest.fixture
def fake(client, line_settings):
    from evcrm.api.liff import get_line_client
    f = FakeLine()
    client.app.dependency_overrides[get_line_client] = lambda: f.client(line_settings)
    return f


def customer(db, line_user_id=None, phone="0812345678"):
    c = Customer(full_name="สมชาย", phone=phone, line_user_id=line_user_id, email="s@example.com")
    db.add(c)
    db.flush()
    v = Vehicle(customer_id=c.id, model="Atto 3", plate="1กข 1234")
    db.add(v)
    db.flush()
    p = Policy(vehicle_id=v.id, kind=PolicyKind.prb, end_date=TODAY + dt.timedelta(days=30))
    db.add(p)
    db.commit()
    return c, p


# ------------------------------------------------------------ signature
def test_verify_signature():
    body = b'{"events":[]}'
    assert verify_signature(SECRET, body, sign(body))
    assert not verify_signature(SECRET, body + b" ", sign(body))       # tampered body
    assert not verify_signature(SECRET, body, sign(body, "other"))     # wrong secret
    assert not verify_signature(SECRET, body, None)                    # missing header
    assert not verify_signature("", body, sign(body, ""))              # unconfigured secret never passes


def post_events(client, events, signature=None):
    body = json.dumps({"destination": "x", "events": events}).encode()
    return client.post("/line/webhook", content=body,
                       headers={"x-line-signature": signature or sign(body), "content-type": "application/json"})


def test_webhook_rejects_bad_signature(client, fake, db):
    customer(db, line_user_id="U1")
    ev = [{"type": "postback", "replyToken": "r", "source": {"userId": "U1"}, "postback": {"data": "action=staff"}}]
    assert post_events(client, ev, signature="forged").status_code == 401
    assert fake.requests == [] and db.query(Interaction).count() == 0
    assert post_events(client, []).status_code == 200  # LINE "Verify" button sends no events


def test_follow_unlinked_gets_registration_link(client, fake, db):
    post_events(client, [{"type": "follow", "replyToken": "r1", "source": {"userId": "Unew"}}])
    (body,) = fake.bodies("/v2/bot/message/reply")
    assert body["messages"][0]["type"] == "flex"
    assert "liff.line.me/123-abc" in json.dumps(body)
    log = db.query(MessageLog).one()
    assert log.kind == "reply" and log.counts_quota is False


def test_postback_quote_and_date_reply_are_logged(client, fake, db):
    c, p = customer(db, line_user_id="U1")
    post_events(client, [
        {"type": "postback", "replyToken": "r1", "source": {"userId": "U1"},
         "postback": {"data": f"action=quote&policy={p.id}"}},
        {"type": "message", "replyToken": "r2", "source": {"userId": "U1"},
         "message": {"type": "text", "id": "1", "text": "15/03/2570"}},
        {"type": "message", "replyToken": "r3", "source": {"userId": "U1"},
         "message": {"type": "text", "id": "2", "text": "สวัสดีครับ"}},
    ])
    kinds = [(i.type, i.policy_id) for i in db.query(Interaction).order_by(Interaction.id)]
    assert kinds == [("quote_request", p.id), ("date_reply", None), ("line_in", None)]
    assert len(fake.bodies("/v2/bot/message/reply")) == 2  # plain chat isn't auto-answered
    assert line_quota_used(db, Settings()) == 0              # replies never count against quota


def test_postback_cannot_touch_someone_elses_policy(client, fake, db):
    _, other_policy = customer(db, line_user_id="U2", phone="0899999999")
    customer(db, line_user_id="U1")
    post_events(client, [{"type": "postback", "replyToken": "r", "source": {"userId": "U1"},
                          "postback": {"data": f"action=quote&policy={other_policy.id}"}}])
    assert db.query(Interaction).one().policy_id is None


# ------------------------------------------------------------ LIFF registration
def test_liff_register_binds_line_and_records_two_consents(client, fake, db, caplog):
    c, _ = customer(db)
    r = client.post("/liff/otp", json={"id_token": "Uabc", "phone": "081-234-5678"})
    assert r.status_code == 200 and r.json()["sent_via"] == "console"
    code = next(rec.getMessage().split(": ")[-1] for rec in caplog.records if "OTP" in rec.getMessage())

    bad = client.post("/liff/register", json={"id_token": "Uabc", "phone": "0812345678", "otp": "000000",
                                              "consent_service": True, "consent_marketing": False})
    assert bad.status_code == 400 or code == "000000"

    r = client.post("/liff/register", json={
        "id_token": "Uabc", "phone": "0812345678", "otp": code,
        "consent_service": True, "consent_marketing": False, "text_version": "2026-11-v1"},
        headers={"x-forwarded-for": "1.2.3.4"})
    assert r.status_code == 200, r.text
    db.rollback()
    db.expire_all()
    assert db.get(Customer, c.id).line_user_id == "Uabc"
    rows = {(x.purpose.value, x.granted, x.text_version, x.ip, x.channel) for x in db.query(Consent)}
    assert rows == {("service", True, "2026-11-v1", "1.2.3.4", "liff"),
                    ("marketing", False, "2026-11-v1", "1.2.3.4", "liff")}
    # OTP is single-use
    again = client.post("/liff/register", json={"id_token": "Uabc", "phone": "0812345678", "otp": code,
                                                "consent_service": True, "consent_marketing": True})
    assert again.status_code == 400


def test_liff_rejects_bad_id_token_and_unknown_phone(client, fake, db):
    customer(db)
    assert client.post("/liff/otp", json={"id_token": "forged", "phone": "0812345678"}).status_code == 401
    assert client.post("/liff/otp", json={"id_token": "Ux", "phone": "0800000000"}).status_code == 404


def test_handover_code_and_line_already_bound(client, fake, db):
    customer(db, line_user_id="Utaken", phone="0899999999")
    c, _ = customer(db)
    code = client.post(f"/admin/customers/{c.id}/handover-code").json()["code"]
    r = client.post("/liff/register", json={"id_token": "Utaken", "phone": "0812345678", "otp": code,
                                            "consent_service": True, "consent_marketing": True})
    assert r.status_code == 409


def test_otp_rate_limit(client, fake, db):
    customer(db)
    codes = [client.post("/liff/otp", json={"id_token": "Ux", "phone": "0812345678"}).status_code
             for _ in range(4)]
    assert codes == [200, 200, 200, 429]


# ------------------------------------------------------------ push + quota
S = Settings(line_channel_secret=SECRET, line_channel_access_token="tok", line_monthly_quota=2)


def test_push_sends_flex_with_retry_key_and_logs_quota(db):
    c, p = customer(db, line_user_id="U1")
    f = FakeLine()
    n = ProviderNotifier(db, S, line=f.client(S), email=False)
    n.email = None
    run(db, TODAY, S, n, dry_run=False)
    (req,) = [r for r in f.requests if r.url.path == "/v2/bot/message/push"]
    body = json.loads(req.content)
    assert body["to"] == "U1" and body["messages"][0]["type"] == "flex"
    bubble = json.dumps(body["messages"][0], ensure_ascii=False)
    assert "Atto 3 · 1กข 1234" in bubble and "พ.ร.บ." in bubble and "action=quote" in bubble
    assert req.headers["X-Line-Retry-Key"]
    r = db.query(Reminder).filter_by(status=ReminderStatus.sent).one()
    assert (r.offset_days, r.provider_msg_id) == (-30, "m-1")
    assert line_quota_used(db, S, TODAY) == 1


def test_estimated_flex_asks_to_confirm(db):
    c, p = customer(db, line_user_id="U1")
    p.is_estimated = True
    db.commit()
    f = FakeLine()
    n = ProviderNotifier(db, S, line=f.client(S), email=False)
    n.email = None
    run(db, TODAY, S, n, dry_run=False)
    bubble = json.dumps(f.bodies("/v2/bot/message/push")[0], ensure_ascii=False)
    assert "action=confirm_date" in bubble and "ประมาณ" in bubble and "เล่มทะเบียน" in bubble


def test_line_monthly_limit_marks_failed_and_stops(db):
    customer(db, line_user_id="U1")
    customer(db, line_user_id="U2", phone="0899999999")
    f = FakeLine(push_status=429, push_body={"message": "You have reached your monthly limit."})
    n = ProviderNotifier(db, S, line=f.client(S), email=False)
    n.email = None
    summary = run(db, TODAY, S, n, dry_run=False)
    assert summary.failed == 1 and summary.skipped == 1  # second: no channel left this run
    assert len(f.bodies("/v2/bot/message/push")) == 1


def test_local_quota_cap_blocks_push_before_calling_line(db):
    for i in range(3):
        customer(db, line_user_id=f"U{i}", phone=f"081000000{i}")
    f = FakeLine()
    n = ProviderNotifier(db, S, line=f.client(S), email=False)
    n.email = None
    run(db, TODAY, S, n, dry_run=False)
    assert len(f.bodies("/v2/bot/message/push")) == 2  # LINE_MONTHLY_QUOTA=2


def test_stats_exposes_quota(client, db, line_settings):
    db.add(MessageLog(channel=ReminderChannel.line, kind="push", counts_quota=True))
    db.add(MessageLog(channel=ReminderChannel.line, kind="reply", counts_quota=False))
    db.commit()
    s = client.get("/admin/stats").json()
    assert (s["line_quota_used"], s["line_quota_limit"]) == (1, 300)
