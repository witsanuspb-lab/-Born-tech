"""Watch manufacturer model pages (zeekrlife.com/th-th) for changes.

    python -m evcrm.sitewatch check                 # fetch, compare with snapshot, print report
    python -m evcrm.sitewatch check --save          # ...and accept the new state as the snapshot
    python -m evcrm.sitewatch import-catalog        # write snapshot specs into catalog_models

Exit codes for `check`: 0 = no change, 3 = changed, 2 = could not fetch / parse.

The check only REPORTS. Nothing in the catalog or the site changes until a person
runs `--save` / `import-catalog` after reading the report. Page content is treated
as data: it is parsed for numbers and text, never executed or followed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import html as htmllib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

DATA_DIR = Path(__file__).parent / "data"
SNAPSHOT = DATA_DIR / "zeekr_snapshot.json"
WATCHED = {
    "ZEEKR 009": "https://www.zeekrlife.com/th-th/models/009",
    "ZEEKR X": "https://www.zeekrlife.com/th-th/models/x",
    "ZEEKR 7X": "https://www.zeekrlife.com/th-th/models/7x",
}
USER_AGENT = "Mozilla/5.0 (compatible; evcrm-sitewatch/1.0; dealer catalog check)"

# --------------------------------------------------------------------- parsing
_NUM = re.compile(r"^[\d.,]+$")


def text_lines(page: str) -> list[str]:
    body = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    text = htmllib.unescape(re.sub(r"<[^>]+>", "\n", body))
    return [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]


def _content(lines: list[str]) -> list[str]:
    """Drop the repeated header nav and the footer; keep the model page body."""
    starts = [i for i, ln in enumerate(lines) if ln.startswith("Thailand/")]
    begin = starts[-1] + 1 if starts else 0
    end = next((i for i in range(len(lines) - 1, begin, -1) if lines[i].startswith("©")), len(lines))
    # footer nav sits right above the copyright: cut at the last model-list block
    for i in range(end - 1, begin, -1):
        if lines[i] == "เกี่ยวกับเรา":
            end = i
            while end > begin and lines[end - 1].upper().startswith("ZEEKR "):
                end -= 1
            break
    return lines[begin:end]


def _hero(body: list[str]) -> list[dict[str, str]]:
    """Big numbers under the model name: value / unit / label triplets before the first CTA."""
    out = []
    for i in range(len(body) - 2):
        if body[i] in ("ทดลองขับ", "ดาวน์โหลดโบรชัวร์"):
            break
        if _NUM.match(body[i]) and not _NUM.match(body[i + 1]):
            out.append({"value": body[i], "unit": body[i + 1], "label": body[i + 2]})
    return out


def _trims(body: list[str]) -> dict[str, dict[str, str]]:
    j = next((i for i, ln in enumerate(body) if ln.lower().startswith("choose your")), None)
    if j is None:
        return {}
    end = next((i for i in range(j, len(body)) if body[i] == "มิติตัวถัง"), len(body))
    block = body[j + 1:end]
    # trim names come first; the first spec label is the first line that repeats later
    k = next((i for i, ln in enumerate(block) if block.count(ln) > 1), None)
    if k is None:
        return {}
    names, specs = block[:k], block[k:]
    first = specs[0]
    chunks, cur = [], []
    for ln in specs:
        if ln == first and cur:
            chunks.append(cur)
            cur = []
        cur.append(ln)
    if cur:
        chunks.append(cur)
    out = {}
    for name, chunk in zip(names, chunks):
        out[name] = {chunk[i]: chunk[i + 1] for i in range(0, len(chunk) - 1, 2)}
    return out


def _dimensions(body: list[str]) -> dict[str, str]:
    j = next((i for i, ln in enumerate(body) if ln == "มิติตัวถัง"), None)
    if j is None:
        return {}
    out, i = {}, j + 1
    while i + 2 < len(body) and len(body[i]) == 1 and body[i].isalpha():
        out[body[i + 1]] = body[i + 2]
        i += 3
    return out


def extract(page: str) -> dict[str, Any]:
    lines = text_lines(page)
    body = _content(lines)
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    images = sorted(set(re.findall(r"https://www\.datocms-assets\.com/\d+/([\w.-]+?\.(?:jpe?g|png|webp|mp4))",
                                   page)))
    if not body:
        raise ValueError("page has no readable content")
    return {
        "title": htmllib.unescape(title.group(1)).strip() if title else None,
        "hero": _hero(body),
        "trims": _trims(body),
        "dimensions": _dimensions(body),
        "text": body,
        "images": images,
    }


# --------------------------------------------------------------------- compare
def compare(old: dict[str, Any] | None, new: dict[str, Any]) -> list[str]:
    """Human-readable changes, most important first. Empty list = no change."""
    if not old:
        return ["(ยังไม่มีข้อมูลครั้งก่อน: บันทึกเป็นจุดเริ่มต้น)"]
    out: list[str] = []
    if old.get("title") != new.get("title"):
        out.append(f"ชื่อหน้า: {old.get('title')!r} -> {new.get('title')!r}")
    if old.get("hero") != new.get("hero"):
        fmt = lambda h: ", ".join(f"{x['value']} {x['unit']} ({x['label']})" for x in h)  # noqa: E731
        out.append(f"ตัวเลขเด่น: {fmt(old.get('hero', []))} -> {fmt(new.get('hero', []))}")
    ot, nt = old.get("trims", {}), new.get("trims", {})
    for name in nt.keys() - ot.keys():
        out.append(f"รุ่นย่อยใหม่: {name} {nt[name]}")
    for name in ot.keys() - nt.keys():
        out.append(f"รุ่นย่อยหายไป: {name}")
    for name in nt.keys() & ot.keys():
        for label in sorted(nt[name].keys() | ot[name].keys()):
            a, b = ot[name].get(label), nt[name].get(label)
            if a != b:
                out.append(f"{name} · {label}: {a} -> {b}")
    if old.get("dimensions") != new.get("dimensions"):
        out.append(f"มิติตัวถัง: {old.get('dimensions')} -> {new.get('dimensions')}")
    oi, ni = set(old.get("images", [])), set(new.get("images", []))
    if oi != ni:
        out.append(f"รูป/วิดีโอ: ใหม่ {len(ni - oi)} ไฟล์, ถูกเอาออก {len(oi - ni)} ไฟล์")
    diff = [ln for ln in difflib.unified_diff(old.get("text", []), new.get("text", []), lineterm="", n=0)
            if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
    if diff:
        out.append(f"ข้อความบนหน้าเปลี่ยน {len(diff)} บรรทัด:")
        out += [f"    {ln[:160]}" for ln in diff[:40]]
        if len(diff) > 40:
            out.append(f"    ... และอีก {len(diff) - 40} บรรทัด")
    return out


# --------------------------------------------------------------------- io
def fetch(url: str, client: httpx.Client | None = None) -> str:
    c = client or httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    r = c.get(url)
    r.raise_for_status()
    return r.text


def load_snapshot(path: Path = SNAPSHOT) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_snapshot(data: dict[str, Any], path: Path = SNAPSHOT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def check(models: dict[str, str], client: httpx.Client | None = None,
          path: Path = SNAPSHOT, save: bool = False) -> tuple[int, str]:
    snap = load_snapshot(path)
    report, changed, failed, new_snap = [], False, False, dict(snap)
    for name, url in models.items():
        try:
            state = extract(fetch(url, client))
        except Exception as e:  # report and keep going with the other models
            report.append(f"## {name}\nอ่านหน้าไม่ได้: {e}\n{url}")
            failed = True
            continue
        old = snap.get(name, {}).get("state")
        changes = compare(old, state)
        if changes:
            changed = True
            report.append(f"## {name} — มีการเปลี่ยนแปลง\n{url}\n" + "\n".join(f"- {c}" for c in changes))
        else:
            report.append(f"## {name} — ไม่เปลี่ยน")
        new_snap[name] = {"url": url, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                          "state": state}
    if save and not failed:
        save_snapshot(new_snap, path)
    code = 2 if failed else (3 if changed else 0)
    return code, "\n\n".join(report)


# --------------------------------------------------------------------- catalog
def _num(s: str | None) -> Decimal | None:
    m = re.search(r"[\d,]+(?:\.\d+)?", s or "")
    return Decimal(m.group(0).replace(",", "")) if m else None


def _pick(specs: dict[str, str], *keys: str) -> str | None:
    for label, value in specs.items():
        if any(k in label for k in keys):
            return value
    return None


def catalog_rows(snap: dict[str, Any]) -> list[dict[str, Any]]:
    """One catalog row per trim. Price stays empty: manufacturer pages don't publish it."""
    rows = []
    for sort_base, (model, entry) in enumerate(snap.items()):
        st = entry["state"]
        idx = next((i for i, ln in enumerate(st["text"]) if ln.upper() == model.upper()), None)
        tagline = st["text"][idx + 1] if idx is not None and idx + 1 < len(st["text"]) else None
        for i, (trim, specs) in enumerate(st["trims"].items()):
            seats = re.match(r"(\d+)-Seater", trim)
            range_label = _pick(specs, "ระยะทาง")
            rows.append({
                "brand": "ZEEKR", "model": model, "variant": trim, "tagline": tagline,
                "range_km": int(_num(range_label)) if _num(range_label) else None,
                "range_standard": next((s for s in ("NEDC", "WLTP", "CLTC")
                                        if s in " ".join(specs)), None),
                "power_hp": int(_num(_pick(specs, "แรงม้า"))) if _num(_pick(specs, "แรงม้า")) else None,
                "accel_s": _num(_pick(specs, "อัตราเร่ง")),
                "drivetrain": _pick(specs, "ระบบขับเคลื่อน"),
                "wheel_in": int(_num(_pick(specs, "ล้อ"))) if _num(_pick(specs, "ล้อ")) else None,
                "seats": int(seats.group(1)) if seats else None,
                "source_url": entry["url"], "sort": sort_base * 10 + i, "active": True,
            })
    return rows


def import_catalog(db, snap: dict[str, Any]) -> tuple[int, int]:
    """Upsert by (brand, model, variant). Keeps price / image / blurb that staff entered."""
    from sqlalchemy import select

    from .models import CatalogModel
    created = updated = 0
    for row in catalog_rows(snap):
        obj = db.scalar(select(CatalogModel).where(
            CatalogModel.brand == row["brand"], CatalogModel.model == row["model"],
            CatalogModel.variant == row["variant"]))
        if obj is None:
            db.add(CatalogModel(**row))
            created += 1
        else:
            for k, v in row.items():
                setattr(obj, k, v)
            updated += 1
    db.commit()
    return created, updated


# --------------------------------------------------------------------- cli
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="evcrm.sitewatch", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--save", action="store_true", help="accept the fetched state as the new snapshot")
    c.add_argument("--model", action="append", choices=sorted(WATCHED), help="limit to these models")
    sub.add_parser("import-catalog")
    args = ap.parse_args(argv)

    if args.cmd == "check":
        models = {m: WATCHED[m] for m in args.model} if args.model else WATCHED
        code, report = check(models, save=args.save)
        print(report)
        return code

    from .db import SessionLocal
    snap = load_snapshot()
    if not snap:
        print("no snapshot yet: run `check --save` first", file=sys.stderr)
        return 2
    with SessionLocal() as db:
        created, updated = import_catalog(db, snap)
    print(f"catalog: {created} created, {updated} updated (prices/photos untouched)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
