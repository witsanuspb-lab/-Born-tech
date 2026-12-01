from evcrm.models import Customer, LeadRaw, Vehicle
from evcrm.services.importer import field_for_header, parse_paste, suggest

SHEET = (
    "ชื่อ-นามสกุล\tเบอร์โทร\tรุ่นรถ\tทะเบียน\tวันจดทะเบียน\tหมายเหตุ\n"
    "สมศรี ดีใจ\t081-234-5678\tAtto 3\t1กข 1234\t15/03/2567\t\n"
    "\n"
    "ลุงหมาย\t\tDolphin\t\tไม่แน่ใจ\tลูกค้าเก่าสาขา 2\n"
)


def test_header_mapping():
    assert field_for_header("ชื่อ-นามสกุล") == "full_name"
    assert field_for_header("รุ่นรถ") == "model"
    assert field_for_header("รุ่นย่อย") == "variant"
    assert field_for_header("วันหมด พ.ร.บ.") == "prb_end"
    assert field_for_header("xyz") is None


def test_parse_paste_keeps_messy_rows():
    blobs = parse_paste(SHEET)
    assert len(blobs) == 2
    assert blobs[1]["วันจดทะเบียน"] == "ไม่แน่ใจ"  # kept verbatim, no validation


def test_parse_paste_without_header_falls_back_to_raw():
    blobs = parse_paste("คุณบี 0822223333 Dolphin\nอะไรก็ได้")
    assert blobs == [{"raw": "คุณบี 0822223333 Dolphin"}, {"raw": "อะไรก็ได้"}]
    assert parse_paste("") == []


def test_suggest():
    s = suggest(parse_paste(SHEET)[0])
    assert s["full_name"] == "สมศรี ดีใจ" and s["phone"] == "0812345678"
    assert s["registered_on"] == "2024-03-15"
    assert "registered_on" not in suggest(parse_paste(SHEET)[1])  # unparseable date dropped
    raw = suggest({"raw": "คุณบี 082-222-3333 Dolphin จด 1/2/2566"})
    assert raw["phone"] == "0822223333" and raw["full_name"] == "คุณบี"
    assert raw["registered_on"] == "2023-02-01"


def test_import_and_promote_flow(client, db):
    r = client.post("/admin/leads_raw/import", json={"text": SHEET, "source": "sheet"})
    assert r.json() == {"imported": 2}
    leads = client.get("/admin/leads_raw").json()
    assert len(leads) == 2 and leads[0]["suggested"]["phone"] == "0812345678"

    body = {"full_name": "สมศรี ดีใจ", "phone": "081-234-5678",
            "vehicle": {"model": "Atto 3", "plate": "1กข 1234", "vin": "lgx123",
                        "registered_on": "2024-03-15"}}
    r = client.post(f"/admin/leads_raw/{leads[0]['id']}/promote", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["merged"] is False and out["vehicle_id"]
    assert db.get(Vehicle, out["vehicle_id"]).vin == "LGX123"

    # promoting twice is refused
    assert client.post(f"/admin/leads_raw/{leads[0]['id']}/promote", json=body).status_code == 409

    # second row with same phone merges into the existing customer; duplicate VIN refused
    r = client.post(f"/admin/leads_raw/{leads[1]['id']}/promote",
                    json={**body, "full_name": "x", "vehicle": {"vin": "LGX123"}})
    assert r.status_code == 409
    r = client.post(f"/admin/leads_raw/{leads[1]['id']}/promote",
                    json={"full_name": "x", "phone": "0812345678", "email": "a@b.co"})
    assert r.json()["merged"] is True
    db.rollback()  # end the test session's snapshot before re-reading
    assert db.query(Customer).count() == 1
    assert db.query(Customer).one().email == "a@b.co"
    assert db.query(LeadRaw).filter_by(processed=False).count() == 0
