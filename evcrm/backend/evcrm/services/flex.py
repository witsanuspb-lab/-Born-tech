"""LINE Flex templates. Buttons are postbacks so a tap starts a free reply conversation."""
from __future__ import annotations

from ..models import Policy
from .messages import ReminderContent

BRAND = "#0f766e"
WARN = "#b45309"


def _row(label: str, value: str, bold: bool = False) -> dict:
    return {
        "type": "box", "layout": "baseline", "spacing": "sm",
        "contents": [
            {"type": "text", "text": label, "color": "#64748b", "size": "sm", "flex": 2},
            {"type": "text", "text": value, "wrap": True, "size": "sm", "flex": 5,
             "weight": "bold" if bold else "regular"},
        ],
    }


def _postback(label: str, data: str, primary: bool = False) -> dict:
    return {
        "type": "button", "style": "primary" if primary else "secondary", "height": "sm",
        **({"color": BRAND} if primary else {}),
        "action": {"type": "postback", "label": label, "data": data, "displayText": label},
    }


def reminder_bubble(policy: Policy, c: ReminderContent) -> dict:
    """model + plate + what expires + date + quote CTA."""
    footer = [_postback("ขอใบเสนอราคาต่ออายุ", f"action=quote&policy={policy.id}", primary=True)]
    if c.is_estimated:
        footer.append(_postback("แจ้งวันที่ตามเล่มทะเบียน", f"action=confirm_date&policy={policy.id}"))
    footer.append(_postback("คุยกับพนักงาน", "action=staff"))

    body = [
        {"type": "text", "text": c.vehicle, "weight": "bold", "size": "lg", "wrap": True},
        {"type": "box", "layout": "vertical", "spacing": "sm", "margin": "md", "contents": [
            _row("รายการ", c.item, bold=True),
            _row("ครบกำหนด", c.date_text, bold=True),
            _row("", c.when),
        ]},
    ]
    if c.is_estimated:
        body.append({"type": "text", "margin": "md", "size": "xs", "color": WARN, "wrap": True,
                     "text": "วันที่นี้คำนวณจากวันจดทะเบียน รบกวนตรวจสอบกับเล่มทะเบียนรถแล้วตอบกลับเพื่อยืนยันค่ะ"})
    else:
        body.append({"type": "text", "margin": "md", "size": "xs", "color": "#64748b", "wrap": True,
                     "text": "กดขอใบเสนอราคา หรือพิมพ์ตอบกลับในแชทนี้ได้เลยค่ะ"})

    return {
        "type": "flex",
        "altText": f"{c.title}: {c.vehicle} {c.date_text}"[:400],
        "contents": {
            "type": "bubble",
            "header": {"type": "box", "layout": "vertical", "backgroundColor": WARN if c.is_estimated else BRAND,
                       "contents": [{"type": "text", "text": c.title, "color": "#ffffff",
                                     "weight": "bold", "wrap": True}]},
            "body": {"type": "box", "layout": "vertical", "contents": body},
            "footer": {"type": "box", "layout": "vertical", "spacing": "sm", "contents": footer},
        },
    }


def register_bubble(url: str) -> dict:
    """Sent (as a free reply) to people who add the OA but are not linked yet."""
    return {
        "type": "flex",
        "altText": "ลงทะเบียนรับประกันแบตเตอรี่ 8 ปี",
        "contents": {
            "type": "bubble",
            "body": {"type": "box", "layout": "vertical", "spacing": "md", "contents": [
                {"type": "text", "text": "ลงทะเบียนรับประกันแบตเตอรี่ 8 ปี", "weight": "bold", "size": "lg", "wrap": True},
                {"type": "text", "wrap": True, "size": "sm", "color": "#475569",
                 "text": "ยืนยันเบอร์โทรที่ใช้ซื้อรถ เพื่อผูกสิทธิ์ประกันแบตเตอรี่และรับแจ้งเตือน พ.ร.บ. / ภาษี / ประกัน ก่อนครบกำหนด"},
            ]},
            "footer": {"type": "box", "layout": "vertical", "contents": [
                {"type": "button", "style": "primary", "color": BRAND,
                 "action": {"type": "uri", "label": "ลงทะเบียน", "uri": url}},
            ]},
        },
    }
