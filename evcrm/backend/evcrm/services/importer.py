"""Legacy-data importer.

Rule: an import never fails. Pasted rows go into leads_raw as text exactly as
typed; cleaning happens later, one row at a time, in the promote step.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Any

from ..phone import normalize_phone
from ..timeutil import parse_loose_date

# canonical field -> header synonyms (Thai + English), compared after normalising
SYNONYMS: dict[str, list[str]] = {
    "full_name": ["ชื่อ", "ชื่อลูกค้า", "ชื่อนามสกุล", "ลูกค้า", "name", "fullname", "customer"],
    "phone": ["เบอร์", "เบอร์โทร", "โทร", "โทรศัพท์", "มือถือ", "phone", "tel", "mobile"],
    "email": ["อีเมล", "อีเมล์", "email", "mail"],
    "address": ["ที่อยู่", "address"],
    "note": ["หมายเหตุ", "note", "notes", "remark"],
    "stage": ["กลุ่ม", "กลุ่มลูกค้า", "ประเภทลูกค้า", "สถานะ", "สถานะลูกค้า", "stage", "status", "customertype"],
    "model": ["รุ่น", "รุ่นรถ", "model"],
    "variant": ["รุ่นย่อย", "variant", "trim"],
    "color": ["สี", "สีรถ", "color", "colour"],
    "vin": ["เลขตัวถัง", "vin", "chassis"],
    "plate": ["ทะเบียน", "เลขทะเบียน", "ป้ายทะเบียน", "plate"],
    "registered_on": ["วันจดทะเบียน", "จดทะเบียน", "วันที่จดทะเบียน", "registered", "registeredon", "registration"],
    "delivered_on": ["วันส่งมอบ", "ส่งมอบ", "delivered", "deliveredon", "delivery"],
    "price": ["ราคา", "ราคารถ", "price"],
    "insurer": ["บริษัทประกัน", "ประกันบริษัท", "insurer"],
    "policy_no": ["เลขกรมธรรม์", "กรมธรรม์", "policyno", "policy"],
    "voluntary_end": ["วันหมดประกัน", "ประกันหมด", "ประกันหมดอายุ", "insuranceend", "voluntaryend"],
    "prb_end": ["พรบหมด", "วันหมดพรบ", "พรบหมดอายุ", "prbend"],
    "tax_end": ["ภาษีหมด", "วันหมดภาษี", "วันครบภาษี", "ภาษีครบ", "taxend"],
}
# a sheet's "กลุ่มลูกค้า" column -> new / booked / existing; also 1/2/3 in that order
STAGE_WORDS: list[tuple[str, tuple[str, ...]]] = [
    ("booked", ("จอง", "book", "reserve", "deposit", "มัดจำ", "รอรับรถ")),
    ("existing", ("เก่า", "existing", "old", "รับรถแล้ว", "ซื้อแล้ว", "owner", "customer")),
    ("new", ("ใหม่", "new", "lead", "สนใจ", "prospect", "ทดลองขับ")),
]
STAGE_NUMBERS = {"1": "new", "2": "booked", "3": "existing"}


def parse_stage(value: str) -> str | None:
    v = str(value).strip().lower()
    if v in STAGE_NUMBERS:
        return STAGE_NUMBERS[v]
    if v[:2] in ("1.", "2.", "3."):
        return STAGE_NUMBERS[v[0]]
    for stage, words in STAGE_WORDS:
        if any(w in v for w in words):
            return stage
    return None


DATE_FIELDS = {"registered_on", "delivered_on", "voluntary_end", "prb_end", "tax_end"}

_NORM_RE = re.compile(r"[\s._\-/()]+")
PHONE_RE = re.compile(r"(?:\+?66|0)[\s-]?\d{1,2}[\s-]?\d{3}[\s-]?\d{3,4}")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
DATE_RE = re.compile(r"\b\d{1,4}[/.-]\d{1,2}[/.-]\d{2,4}\b")


def _norm(s: str) -> str:
    return _NORM_RE.sub("", str(s).lower())


def field_for_header(header: str) -> str | None:
    """Best canonical field for a column header: exact match, else longest synonym contained."""
    key = _norm(header)
    if not key:
        return None
    best, best_len = None, 0
    for field, syns in SYNONYMS.items():
        for syn in syns:
            n = _norm(syn)
            if key == n:
                return field
            if n in key and len(n) > best_len:
                best, best_len = field, len(n)
    return best


def parse_paste(text: str) -> list[dict[str, Any]]:
    """Turn pasted spreadsheet text into blobs. Header row -> dicts; otherwise {'raw': line}."""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return []
    first = lines[0]
    delim = "\t" if "\t" in first else ("," if first.count(",") >= 2 else None)
    if delim is None:
        return [{"raw": ln.strip()} for ln in lines]

    rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delim))
    header = [h.strip() for h in rows[0]]
    looks_like_header = sum(1 for h in header if field_for_header(h)) >= max(1, len(header) // 3)
    if not looks_like_header:
        return [{"raw": ln.strip(), "cells": [c.strip() for c in r]} for ln, r in zip(lines, rows)]

    blobs = []
    for r in rows[1:]:
        blob: dict[str, Any] = {}
        for i, cell in enumerate(r):
            key = header[i] if i < len(header) and header[i] else f"col{i + 1}"
            if cell.strip():
                blob[key] = cell.strip()
        if blob:
            blobs.append(blob)
    return blobs


def suggest(blob: dict[str, Any]) -> dict[str, Any]:
    """Best-effort guess of canonical fields, used to pre-fill the promote form."""
    out: dict[str, Any] = {}
    for key, value in blob.items():
        if key in ("raw", "cells"):
            continue
        field = field_for_header(key)
        if field and field not in out and value not in (None, ""):
            out[field] = str(value).strip()

    raw = blob.get("raw")
    if raw:
        text = str(raw)
        if "phone" not in out and (m := PHONE_RE.search(text)):
            out["phone"] = m.group(0)
            # legacy rows are usually "name phone ...": the name is what precedes the phone
            if "full_name" not in out and text[: m.start()].strip(" ,;:"):
                out["full_name"] = text[: m.start()].strip(" ,;:")
            text = text.replace(m.group(0), " ")
        if "email" not in out and (m := EMAIL_RE.search(text)):
            out["email"] = m.group(0)
            text = text.replace(m.group(0), " ")
        if "registered_on" not in out and (m := DATE_RE.search(text)):
            out["registered_on"] = m.group(0)
        if "full_name" not in out:
            name = re.split(r"\d|ทะเบียน", text)[0].strip(" ,;")
            if name:
                out["full_name"] = name

    if "phone" in out:
        out["phone"] = normalize_phone(out["phone"]) or out["phone"]
    if "stage" in out:
        out["stage"] = parse_stage(out["stage"])
    for f in DATE_FIELDS & out.keys():
        parsed = parse_loose_date(out[f])
        out[f] = parsed.isoformat() if parsed else None
    return {k: v for k, v in out.items() if v not in (None, "")}
