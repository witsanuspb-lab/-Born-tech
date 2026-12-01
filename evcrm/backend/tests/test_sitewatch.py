"""Site watcher: parsing, change report, report-only behaviour. Network is faked."""
from decimal import Decimal

import httpx

from evcrm import sitewatch as sw
from evcrm.models import CatalogModel


def page(range_fwd="712 กม.", extra_trim=False, img="a1.jpg", tagline="Every Journey Shines"):
    trims = ["7-Seater Standard FWD", "6-Seater Flagship AWD"] + (["8-Seater Business"] if extra_trim else [])
    specs = [("อัตราเร่ง (0-100 กม./ชม.)", "7.9 วินาที", "4.5 วินาที", "6.0 วินาที"),
             ("ระบบขับเคลื่อน", "ขับเคลื่อนล้อหน้า", "ขับเคลื่อนสี่ล้ออัตโนมัติ", "ขับเคลื่อนล้อหลัง"),
             ("ระยะทางวิ่งสูงสุด (NEDC)", range_fwd, "686 กม.", "650 กม."),
             ("กำลังสูงสุด (แรงม้า)", "335", "603", "400"),
             ("ขนาดล้ออัลลอย (นิ้ว)", "19", "20", "19")]
    rows = "".join(f"<div>{label}</div><div>{vals[i]}</div>" for i in range(len(trims)) for label, *vals in specs)
    return f"""<html><head><title>Model 009 | test</title><script>var x="<div>ignored</div>"</script></head><body>
<nav><a>รุ่นรถยนต์</a><a>ทดลองขับ</a><span>Thailand/ภาษาไทย</span></nav>
<nav><a>ZEEKR 009</a><span>Thailand/ภาษาไทย</span></nav>
<h1>ZEEKR 009</h1><p>{tagline}</p>
<b>686</b><i>km</i><p>ระยะทางการขับขี่สูงสุด (NEDC)</p>
<b>4.5</b><i>s</i><p>อัตราเร่ง 0-100 กม./ชม. (AWD)</p>
<a>ทดลองขับ</a><a>ดาวน์โหลดโบรชัวร์</a>
<img src="https://www.datocms-assets.com/1234/{img}">
<h2>Choose Your ZEEKR 009</h2>{''.join(f'<li>{t}</li>' for t in trims)}{rows}
<h3>มิติตัวถัง</h3><i>A</i><p>ความกว้าง</p><p>2,024 มม.</p><i>B</i><p>ความยาว</p><p>5,209 มม.</p>
<footer><a>ZEEKR X</a><a>ZEEKR 009</a><a>เกี่ยวกับเรา</a><a>ข่าว</a><p>© 2026 test</p></footer></body></html>"""


def test_extract():
    st = sw.extract(page())
    assert st["title"] == "Model 009 | test"
    assert st["hero"][0] == {"value": "686", "unit": "km", "label": "ระยะทางการขับขี่สูงสุด (NEDC)"}
    assert st["trims"]["7-Seater Standard FWD"]["ระยะทางวิ่งสูงสุด (NEDC)"] == "712 กม."
    assert st["trims"]["6-Seater Flagship AWD"]["ขนาดล้ออัลลอย (นิ้ว)"] == "20"
    assert st["dimensions"] == {"ความกว้าง": "2,024 มม.", "ความยาว": "5,209 มม."}
    assert st["images"] == ["a1.jpg"]
    assert "ignored" not in " ".join(st["text"])          # script content never parsed as text
    assert st["text"][0] == "ZEEKR 009" and "© 2026 test" not in st["text"]


def test_compare_reports_spec_trim_text_and_image_changes():
    old = sw.extract(page())
    assert sw.compare(old, sw.extract(page())) == []
    changes = sw.compare(old, sw.extract(page(range_fwd="720 กม.", extra_trim=True, img="b2.jpg", tagline="New")))
    text = "\n".join(changes)
    assert "7-Seater Standard FWD · ระยะทางวิ่งสูงสุด (NEDC): 712 กม. -> 720 กม." in text
    assert "รุ่นย่อยใหม่: 8-Seater Business" in text
    assert "รูป/วิดีโอ: ใหม่ 1 ไฟล์, ถูกเอาออก 1 ไฟล์" in text
    assert "+New" in text and "-Every Journey Shines" in text


def client_for(pages):
    def handler(req):
        body = pages.get(str(req.url))
        return httpx.Response(200, text=body) if body else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_check_is_report_only_unless_save(tmp_path):
    snap = tmp_path / "snap.json"
    url = "https://example.test/009"
    code, report = sw.check({"M": url}, client_for({url: page()}), snap, save=True)
    assert code == 3 and "จุดเริ่มต้น" in report and snap.exists()

    code, report = sw.check({"M": url}, client_for({url: page()}), snap)
    assert code == 0 and "ไม่เปลี่ยน" in report

    before = snap.read_text()
    code, report = sw.check({"M": url}, client_for({url: page(range_fwd="700 กม.")}), snap)
    assert code == 3 and "712 กม. -> 700 กม." in report
    assert snap.read_text() == before               # report only: snapshot untouched


def test_check_fetch_error_does_not_overwrite_snapshot(tmp_path):
    snap = tmp_path / "snap.json"
    url = "https://example.test/009"
    sw.check({"M": url}, client_for({url: page()}), snap, save=True)
    before = snap.read_text()
    code, report = sw.check({"M": url, "N": "https://example.test/gone"}, client_for({url: page()}), snap, save=True)
    assert code == 2 and "อ่านหน้าไม่ได้" in report and snap.read_text() == before


def test_import_catalog_keeps_staff_price_and_photo(db):
    snap = {"ZEEKR 009": {"url": "https://example.test/009", "state": sw.extract(page())}}
    assert sw.import_catalog(db, snap) == (2, 0)
    row = db.query(CatalogModel).filter_by(variant="7-Seater Standard FWD").one()
    assert (row.brand, row.seats, row.range_km, row.power_hp, row.accel_s, row.range_standard, row.tagline) == \
        ("ZEEKR", 7, 712, 335, Decimal("7.9"), "NEDC", "Every Journey Shines")
    assert row.price is None                         # manufacturer page has no price
    row.price, row.image_url = Decimal("2999000"), "/cars/009.jpg"
    db.commit()
    snap["ZEEKR 009"]["state"] = sw.extract(page(range_fwd="720 กม."))
    assert sw.import_catalog(db, snap) == (0, 2)
    db.refresh(row)
    assert (row.range_km, row.price, row.image_url) == (720, Decimal("2999000"), "/cars/009.jpg")


def test_committed_snapshot_parses():
    snap = sw.load_snapshot()
    rows = sw.catalog_rows(snap)
    assert {r["variant"] for r in rows} >= {"7-Seater Standard FWD", "7-Seater Premium AWD", "6-Seater Flagship AWD"}
