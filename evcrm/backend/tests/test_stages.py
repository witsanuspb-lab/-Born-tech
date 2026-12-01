"""Customer groups: ลูกค้าใหม่ (new) / ลูกค้าจอง (booked) / ลูกค้าเก่า (existing)."""
from evcrm.api import public
from tests.test_public import LEAD


def setup_function():
    public._hits.clear()


def _import(client, text):
    client.post("/admin/import", json={"text": text, "source": "paste"})
    return client.get("/admin/leads_raw").json()


def _web_lead(client):
    client.post("/public/leads", json=LEAD)
    return next(r for r in client.get("/admin/leads_raw").json() if r["source"] == "storefront")


def test_storefront_lead_defaults_to_new(client):
    lead = _web_lead(client)
    out = client.post(f"/admin/leads_raw/{lead['id']}/promote", json={"full_name": "นภา", "phone": "0815551234"}).json()
    assert client.get(f"/admin/customers/{out['customer_id']}").json()["stage"] == "new"


def test_lead_with_a_car_defaults_to_existing(client):
    lead = _web_lead(client)
    out = client.post(f"/admin/leads_raw/{lead['id']}/promote", json={
        "full_name": "สมชาย", "phone": "0811112222", "vehicle": {"model": "ZEEKR 009", "plate": "1กก 1234"}}).json()
    c = client.get(f"/admin/customers/{out['customer_id']}").json()
    assert c["stage"] == "existing"
    imp = next(i for i in c["interactions"] if i["type"] == "import")
    assert "ลูกค้าเก่า" in imp["body"]


def test_staff_choice_wins_on_promote(client):
    lead = _web_lead(client)
    out = client.post(f"/admin/leads_raw/{lead['id']}/promote",
                      json={"full_name": "นภา", "phone": "0815551234", "stage": "booked"}).json()
    assert client.get(f"/admin/customers/{out['customer_id']}").json()["stage"] == "booked"


def test_merge_keeps_stage_unless_picked(client):
    cid = client.post("/admin/customers", json={"full_name": "เก่า", "phone": "0815551234", "stage": "booked"}).json()["id"]
    lead = _web_lead(client)
    out = client.post(f"/admin/leads_raw/{lead['id']}/promote", json={"full_name": "นภา", "phone": "0815551234"}).json()
    assert out["merged"] and out["customer_id"] == cid
    assert client.get(f"/admin/customers/{cid}").json()["stage"] == "booked"


def test_filter_and_counts(client):
    for name, phone, stage in (("ก", "0810000001", "new"), ("ข", "0810000002", "booked"),
                               ("ค", "0810000003", "booked"), ("ง", "0810000004", "existing")):
        client.post("/admin/customers", json={"full_name": name, "phone": phone, "stage": stage})
    assert client.get("/admin/customers/counts").json() == {"new": 1, "booked": 2, "existing": 1, "all": 4}
    booked = client.get("/admin/customers?stage=booked").json()
    assert sorted(r["full_name"] for r in booked) == ["ข", "ค"]
    assert all(r["stage"] == "booked" for r in booked)
    assert client.get("/admin/customers?stage=bogus").status_code == 422


def test_change_stage_logs_history(client):
    cid = client.post("/admin/customers", json={"full_name": "ก", "phone": "0810000001"}).json()["id"]
    r = client.post(f"/admin/customers/{cid}/stage", json={"stage": "booked", "note": "จอง ZEEKR 009 มัดจำ 50,000"})
    assert r.status_code == 200 and r.json()["stage"] == "booked"
    log = [i for i in client.get(f"/admin/customers/{cid}").json()["interactions"] if i["type"] == "stage"]
    assert len(log) == 1
    assert log[0]["body"] == "ลูกค้าใหม่ → ลูกค้าจอง · จอง ZEEKR 009 มัดจำ 50,000"
    # same stage, no note: nothing to log
    client.post(f"/admin/customers/{cid}/stage", json={"stage": "booked"})
    assert len([i for i in client.get(f"/admin/customers/{cid}").json()["interactions"] if i["type"] == "stage"]) == 1


def test_patch_stage_is_logged(client):
    cid = client.post("/admin/customers", json={"full_name": "ก", "phone": "0810000001"}).json()["id"]
    assert client.patch(f"/admin/customers/{cid}", json={"stage": "existing"}).json()["stage"] == "existing"
    assert any(i["type"] == "stage" for i in client.get(f"/admin/customers/{cid}").json()["interactions"])


def test_adding_a_car_makes_existing(client):
    cid = client.post("/admin/customers", json={"full_name": "ก", "phone": "0810000001", "stage": "booked"}).json()["id"]
    assert client.post("/admin/vehicles", json={"customer_id": cid, "model": "ZEEKR 009", "plate": "1กก 1234"}).status_code == 201
    c = client.get(f"/admin/customers/{cid}").json()
    assert c["stage"] == "existing"
    log = next(i for i in c["interactions"] if i["type"] == "stage")
    assert log["body"] == "ลูกค้าจอง → ลูกค้าเก่า · รับรถ ZEEKR 009 1กก 1234"
    # a second car does not log again
    client.post("/admin/vehicles", json={"customer_id": cid, "model": "ZEEKR X"})
    assert len([i for i in client.get(f"/admin/customers/{cid}").json()["interactions"] if i["type"] == "stage"]) == 1


def test_create_vehicle_unknown_customer_is_404(client):
    assert client.post("/admin/vehicles", json={"customer_id": 999, "model": "ZEEKR X"}).status_code == 404


def test_sheet_column_suggests_stage():
    from evcrm.services.importer import parse_paste, suggest
    rows = parse_paste("ชื่อ\tเบอร์\tกลุ่มลูกค้า\nก\t0810000001\tลูกค้าจอง\nข\t0810000002\t3\nค\t0810000003\tลูกค้าใหม่\nง\t0810000004\t???")
    assert [suggest(r).get("stage") for r in rows] == ["booked", "existing", "new", None]
