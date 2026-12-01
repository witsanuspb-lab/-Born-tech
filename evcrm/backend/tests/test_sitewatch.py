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


# ------------------------------------------------------------------ images
def image_page(name="7x-white.png", prefix="1755246002-"):
    return (f'<html><body><span>Thailand/ภาษาไทย</span><h1>ZEEKR 7X</h1>'
            f'<img src="https://www.datocms-assets.com/1234/{prefix}{name}?auto=format">'
            f'<img src="https://www.datocms-assets.com/1234/99-hero.jpg"></body></html>')


def test_find_asset_ignores_upload_prefix():
    assert sw.find_asset(image_page(), "7x-white.png") == "https://www.datocms-assets.com/1234/1755246002-7x-white.png"
    assert sw.find_asset(image_page(prefix="1800000000-"), "7x-white.png").endswith("1800000000-7x-white.png")
    assert sw.find_asset(image_page(), "7x-black.png") is None
    assert sw.find_asset(image_page(name="old-7x-white.png"), "7x-white.png") is None  # no partial-name match


def test_fetch_images_downloads_resized_webp_and_reports_missing(tmp_path, monkeypatch):
    import json
    cfg = tmp_path / "images.json"
    cfg.write_text(json.dumps({"ZEEKR 7X": {"cutout": "7x-white.png", "photos": [
        {"file": "hero.jpg", "alt": "ภาพนอก"}, {"file": "gone.jpg", "alt": "หายไป"}]}}), encoding="utf-8")
    monkeypatch.setattr(sw, "WATCHED", {"ZEEKR 7X": "https://zeekr.test/7x"})
    asked = []

    def handler(req):
        asked.append(str(req.url))
        if req.url.host == "zeekr.test":
            return httpx.Response(200, text=image_page())
        return httpx.Response(200, content=b"RIFF....WEBP", headers={"content-type": "image/webp"})

    out = tmp_path / "cars"
    manifest, problems = sw.fetch_images(httpx.Client(transport=httpx.MockTransport(handler)), cfg, out,
                                         tmp_path / "manifest.json")
    files = manifest["ZEEKR 7X"]["files"]
    assert set(files) == {"cutout", "photo-1"}
    assert (out / "zeekr-7x" / "cutout.webp").read_bytes() == b"RIFF....WEBP"
    assert files["photo-1"] == {"src": "/cars/zeekr-7x/photo-1.webp", "alt": "ภาพนอก",
                                "source": "https://www.datocms-assets.com/1234/99-hero.jpg", "bytes": 12}
    assert any("fm=webp" in u and "w=1800" in u for u in asked)  # cut-out resized server side
    assert len(problems) == 1 and "gone.jpg" in problems[0]
    assert json.loads((tmp_path / "manifest.json").read_text())["ZEEKR 7X"]["page"] == "https://zeekr.test/7x"


def test_fetch_images_rejects_non_image_response(tmp_path, monkeypatch):
    import json
    cfg = tmp_path / "images.json"
    cfg.write_text(json.dumps({"ZEEKR 7X": {"cutout": "7x-white.png"}}), encoding="utf-8")
    monkeypatch.setattr(sw, "WATCHED", {"ZEEKR 7X": "https://zeekr.test/7x"})

    def handler(req):
        if req.url.host == "zeekr.test":
            return httpx.Response(200, text=image_page())
        return httpx.Response(200, text="<html>blocked</html>", headers={"content-type": "text/html"})

    manifest, problems = sw.fetch_images(httpx.Client(transport=httpx.MockTransport(handler)), cfg, tmp_path,
                                         tmp_path / "manifest.json")
    assert manifest == {} and "not an image" in problems[0]
    assert not (tmp_path / "zeekr-7x" / "cutout.webp").exists()


def test_apply_images_sets_cutout_and_photos(db):
    snap = {"ZEEKR 009": {"url": "u", "state": sw.extract(page())}}
    sw.import_catalog(db, snap)
    manifest = {"ZEEKR 009": {"files": {
        "cutout": {"src": "/cars/zeekr-009/cutout.webp", "alt": "ZEEKR 009"},
        "photo-2": {"src": "/cars/zeekr-009/photo-2.webp", "alt": "ภายใน"},
        "photo-1": {"src": "/cars/zeekr-009/photo-1.webp", "alt": "ภายนอก"}}}}
    assert sw.apply_images(db, manifest) == 2
    row = db.query(CatalogModel).first()
    assert row.image_url == "/cars/zeekr-009/cutout.webp"
    assert [p["src"] for p in row.photos] == ["/cars/zeekr-009/photo-1.webp", "/cars/zeekr-009/photo-2.webp"]
    sw.import_catalog(db, snap)  # spec refresh keeps the photos
    db.refresh(row)
    assert row.image_url == "/cars/zeekr-009/cutout.webp"


def test_committed_images_match_manifest():
    manifest = sw.load_manifest()
    assert set(manifest) == {"ZEEKR 009", "ZEEKR X", "ZEEKR 7X"}
    for entry in manifest.values():
        for f in entry["files"].values():
            assert (sw.PUBLIC_CARS.parent / f["src"].lstrip("/")).exists(), f["src"]


def test_trim_transparent_crops_empty_margin():
    import io

    from PIL import Image
    im = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    im.paste((255, 255, 255, 255), (100, 80, 300, 120))  # the "car"
    buf = io.BytesIO()
    im.save(buf, "WEBP", lossless=True)
    out = Image.open(io.BytesIO(sw.trim_transparent(buf.getvalue())))
    assert out.width < 220 and out.height < 50
    assert sw.trim_transparent(b"not an image") == b"not an image"  # never throws, keeps the bytes


def test_init_catalog_only_fills_an_empty_catalog(db):
    msg = sw.init_catalog(db)
    assert msg.startswith("catalog: loaded 8 trims, photos on 8"), msg
    row = db.query(CatalogModel).filter_by(model="ZEEKR X").first()
    assert row.image_url == "/cars/zeekr-x/cutout.webp" and row.photos
    row.price = Decimal("1399000")
    db.commit()
    assert sw.init_catalog(db) == "catalog: already has rows, left as is"
    db.refresh(row)
    assert row.price == Decimal("1399000")
