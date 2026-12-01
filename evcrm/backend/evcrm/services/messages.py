"""Customer-facing reminder copy (Thai). Plain text here; LINE Flex wraps the same content."""
from __future__ import annotations

from dataclasses import dataclass

from ..models import Policy, PolicyKind, PolicyTier
from ..settings import get_settings
from ..timeutil import thai_date

KIND_LABEL = {
    PolicyKind.prb: "พ.ร.บ.",
    PolicyKind.tax: "ภาษีรถยนต์ประจำปี",
    PolicyKind.voluntary: "ประกันภัยรถยนต์",
    PolicyKind.battery: "ประกันแบตเตอรี่",
    PolicyKind.charger: "ประกันเครื่องชาร์จ",
}
TIER_LABEL = {PolicyTier.t1: "ชั้น 1", PolicyTier.t2plus: "ชั้น 2+", PolicyTier.t3: "ชั้น 3"}


def when_text(offset_days: int) -> str:
    if offset_days < 0:
        return f"อีก {-offset_days} วัน"
    if offset_days == 0:
        return "ครบกำหนดวันนี้"
    return f"เลยกำหนดมา {offset_days} วันแล้ว"


@dataclass
class ReminderContent:
    title: str            # "พ.ร.บ. ใกล้ครบกำหนด"
    item: str             # "ประกันภัยรถยนต์ ชั้น 1"
    vehicle: str          # "Atto 3 · 1กข 1234 กทม"
    date_text: str        # "28 พ.ย. 2569" or "ประมาณ 28 พ.ย. 2569"
    when: str
    is_estimated: bool
    body: str             # full plain-text message (email / SMS / LINE altText source)
    customer_name: str


def build_reminder(policy: Policy, offset_days: int) -> ReminderContent:
    s = get_settings()
    v = policy.vehicle
    c = v.customer
    item = KIND_LABEL[policy.kind] + (f" {TIER_LABEL[policy.tier]}" if policy.tier else "")
    vehicle = " · ".join(x for x in (v.model, v.plate) if x) or "รถของคุณ"
    date = thai_date(policy.end_date)
    when = when_text(offset_days)
    name = c.full_name

    if policy.is_estimated:
        # do NOT assert the date: we only know the registration anniversary
        title = f"ช่วยยืนยันวันครบกำหนด{KIND_LABEL[policy.kind]}"
        date_text = f"ประมาณ {date}"
        body = (
            f"สวัสดีค่ะ คุณ{name}\n"
            f"จากวันจดทะเบียนรถ {vehicle} เราคาดว่า{item}จะครบกำหนดประมาณวันที่ {date}\n"
            f"รบกวนตรวจสอบวันที่จริงในเล่มทะเบียนรถ แล้วพิมพ์ตอบกลับวันที่ให้เราได้เลยค่ะ "
            f"เราจะได้เตือนให้ตรงวัน และเตรียมใบเสนอราคาต่ออายุให้ค่ะ\n— {s.shop_name}"
        )
    else:
        title = f"{KIND_LABEL[policy.kind]}ใกล้ครบกำหนด" if offset_days < 0 else f"{KIND_LABEL[policy.kind]}ครบกำหนดแล้ว"
        date_text = date
        lines = [
            f"สวัสดีค่ะ คุณ{name}",
            f"{item}ของรถ {vehicle} ครบกำหนดวันที่ {date} ({when})",
        ]
        if policy.kind == PolicyKind.prb and offset_days >= 0:
            lines.append("รถที่ไม่มี พ.ร.บ. จะต่อภาษีไม่ได้และมีโทษปรับ ต่อได้ทันทีค่ะ")
        lines.append("ตอบกลับข้อความนี้เพื่อขอใบเสนอราคาต่ออายุได้เลยค่ะ")
        lines.append(f"— {s.shop_name}" + (f" โทร {s.shop_phone}" if s.shop_phone else ""))
        body = "\n".join(lines)

    return ReminderContent(title=title, item=item, vehicle=vehicle, date_text=date_text, when=when,
                           is_estimated=policy.is_estimated, body=body, customer_name=name)
