"""Build the claude.ai storefront page (index.html) from data.json. Values are HTML-escaped."""
import html, json, sys
from pathlib import Path

site = Path(sys.argv[1])
models = json.loads((site / "data.json").read_text(encoding="utf-8"))
e = lambda v: html.escape(str(v), quote=True)
rel = lambda p: p.lstrip("/")

def best(m, key, fn):
    vals = [t[key] for t in m["trims"] if t.get(key) is not None]
    return fn(vals) if vals else None

def headline(m):
    seats = sorted({t["seats"] for t in m["trims"] if t.get("seats")})
    return dict(range=best(m, "range_km", max), std=next((t["range_standard"] for t in m["trims"] if t.get("range_standard")), ""),
                accel=best(m, "accel_s", min), power=best(m, "power_hp", max), seats=" / ".join(map(str, seats)))

def num(v):
    return f"{v:g}" if isinstance(v, float) else str(v)

ROWS = [("ระยะทางวิ่งสูงสุด", lambda t: f"{t['range_km']} กม. ({t['range_standard']})" if t.get("range_km") else None),
        ("อัตราเร่ง 0–100 กม./ชม.", lambda t: f"{num(t['accel_s'])} วินาที" if t.get("accel_s") else None),
        ("กำลังสูงสุด", lambda t: f"{t['power_hp']} แรงม้า" if t.get("power_hp") else None),
        ("ระบบขับเคลื่อน", lambda t: t.get("drivetrain")),
        ("จำนวนที่นั่ง", lambda t: f"{t['seats']} ที่นั่ง" if t.get("seats") else None),
        ("ล้อ", lambda t: f"{t['wheel_in']} นิ้ว" if t.get("wheel_in") else None),
        ("ราคา", lambda t: "สอบถามราคาที่โชว์รูม")]

def stat(value, unit, label):
    return f'<div class="stat"><dt>{e(label)}</dt><dd><span class="stat-v">{e(value)}</span> <span class="stat-u">{e(unit)}</span></dd></div>'

def model_section(m, i, hero_src):
    h = headline(m)
    slug = m["name"].lower().replace(" ", "-")
    stats = "".join(x for x in [
        h["range"] and stat(h["range"], "กม.", f"วิ่งได้สูงสุด ({h['std']})"),
        h["accel"] and stat(num(h["accel"]), "วินาที", "0–100 กม./ชม. (รุ่นที่เร็วที่สุด)"),
        h["power"] and stat(h["power"], "แรงม้า", "กำลังสูงสุด"),
        h["seats"] and stat(h["seats"], "ที่นั่ง", "ห้องโดยสาร")] if x)
    photos = [p for p in (m.get("photos") or []) if p["src"] != hero_src][:2]
    gallery = "".join(f'<figure><img src="{e(rel(p["src"]))}" alt="{e(p["alt"])}" loading="lazy" decoding="async"></figure>' for p in photos)
    rows = [(label, f) for label, f in ROWS if any(f(t) for t in m["trims"])]
    head = "".join(f'<th scope="col">{e(t["variant"])}</th>' for t in m["trims"])
    body = "".join(f'<tr><th scope="row">{e(label)}</th>' + "".join(f'<td>{e(f(t) or "–")}</td>' for t in m["trims"]) + "</tr>" for label, f in rows)
    dims = " · ".join(f"{e(k)} {e(v)}" for k, v in m.get("dimensions", {}).items())
    return f'''
<article class="model" id="{e(slug)}" aria-labelledby="{e(slug)}-name">
  <div class="stage">
    <img class="cutout" src="{e(rel(m["image_url"]))}" alt="{e(m["name"])} ภาพด้านข้าง" {"" if i == 0 else 'loading="lazy"'} decoding="async">
  </div>
  <div class="model-head">
    <div>
      <p class="eyebrow">ZEEKR</p>
      <h3 id="{e(slug)}-name">{e(m["name"])}</h3>
      <p class="tagline">{e(m.get("tagline") or "")}</p>
    </div>
    <a class="btn btn-dark" href="#test-drive">นัดทดลองขับ {e(m["name"])}</a>
  </div>
  <dl class="stats">{stats}</dl>
  {f'<div class="gallery g{len(photos)}">{gallery}</div>' if photos else ""}
  <h4>เลือกรุ่นย่อย</h4>
  <div class="table-wrap"><table>
    <caption class="sr-only">เปรียบเทียบรุ่นย่อย {e(m["name"])}</caption>
    <thead><tr><th scope="col">รุ่นย่อย</th>{head}</tr></thead>
    <tbody>{body}</tbody>
  </table></div>
  <p class="fine">ขนาดตัวถัง: {dims}. ข้อมูลจำเพาะจากเว็บไซต์ ZEEKR ประเทศไทย ระยะทางวิ่งอ้างอิงผลทดสอบในห้องปฏิบัติการตามมาตรฐาน NEDC ระยะจริงขึ้นอยู่กับสภาพการขับขี่ ·
    <a href="{e(m["source"])}" target="_blank" rel="noopener">ดูรายละเอียดที่ ZEEKR</a></p>
</article>'''

hero_m = models[0]
hero_photo = (hero_m.get("photos") or [None])[0]
fh = headline(hero_m)
sections = "".join(model_section(m, i, hero_photo["src"] if hero_photo and i == 0 else None) for i, m in enumerate(models))
nav_models = "".join(f'<a href="#{e(m["name"].lower().replace(" ", "-"))}">{e(m["name"])}</a>' for m in models)

page = (Path(sys.argv[2]).read_text(encoding="utf-8")
        .replace("{{HERO_SRC}}", e(rel(hero_photo["src"])))
        .replace("{{HERO_ALT}}", e(hero_photo["alt"]))
        .replace("{{HERO_MODEL}}", e(hero_m["name"]))
        .replace("{{HERO_TAGLINE}}", e(hero_m.get("tagline") or ""))
        .replace("{{HERO_RANGE}}", e(fh["range"])).replace("{{HERO_STD}}", e(fh["std"]))
        .replace("{{HERO_ACCEL}}", e(num(fh["accel"]))).replace("{{HERO_POWER}}", e(fh["power"]))
        .replace("{{NAV_MODELS}}", nav_models)
        .replace("{{MODELS}}", sections))
(site / "index.html").write_text(page, encoding="utf-8")
print("index.html", len(page), "bytes")
