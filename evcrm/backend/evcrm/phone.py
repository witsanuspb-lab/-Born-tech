import re


def normalize_phone(raw: str | None) -> str | None:
    """Thai mobile/landline to a canonical local form: '+66 81-234-5678' -> '0812345678'."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if digits.startswith("66") and len(digits) in (10, 11):
        digits = "0" + digits[2:]
    return digits or None


def is_valid_thai_phone(phone: str | None) -> bool:
    """Normalised Thai number: 0 + 8 digits (landline) or 0 + 9 digits (mobile)."""
    return bool(phone) and phone.isdigit() and phone.startswith("0") and len(phone) in (9, 10)
