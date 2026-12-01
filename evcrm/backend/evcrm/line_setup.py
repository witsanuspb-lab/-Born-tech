"""One-off LINE setup helpers.

    python -m evcrm.line_setup check                         # token works? quota?
    python -m evcrm.line_setup richmenu --image menu.png     # 3-button rich menu, set as default
    python -m evcrm.line_setup richmenu --placeholder        # plain coloured image, for testing

Rich menu image: 2500 x 843 px, PNG/JPEG, < 1 MB, three equal columns:
    [ ต่อประกัน | นัดเข้าศูนย์ | คุยกับพนักงาน ]
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib

import httpx

from .settings import get_settings

W, H = 2500, 843
BUTTONS = [("ต่อประกัน", "action=renew"), ("นัดเข้าศูนย์", "action=service"), ("คุยกับพนักงาน", "action=staff")]


def richmenu_body() -> dict:
    col = W // 3
    return {
        "size": {"width": W, "height": H},
        "selected": True,
        "name": "evcrm-main",
        "chatBarText": "เมนู",
        "areas": [
            {"bounds": {"x": i * col, "y": 0, "width": col if i < 2 else W - 2 * col, "height": H},
             "action": {"type": "postback", "label": label, "data": data, "displayText": label}}
            for i, (label, data) in enumerate(BUTTONS)
        ],
    }


def placeholder_png() -> bytes:
    """Three flat colour blocks (no text). Replace with a designed image before launch."""
    colours = [(15, 118, 110), (14, 116, 144), (100, 116, 139)]
    col = W // 3
    row = b"".join(bytes(colours[min(x // col, 2)]) for x in range(W))
    raw = b"".join(b"\x00" + row for _ in range(H))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="evcrm.line_setup", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    rm = sub.add_parser("richmenu")
    g = rm.add_mutually_exclusive_group(required=True)
    g.add_argument("--image")
    g.add_argument("--placeholder", action="store_true")
    args = ap.parse_args(argv)

    s = get_settings()
    if not s.line_channel_access_token:
        print("LINE_CHANNEL_ACCESS_TOKEN is not set", file=sys.stderr)
        return 2
    auth = {"Authorization": f"Bearer {s.line_channel_access_token}"}
    api = httpx.Client(base_url=s.line_api_base, headers=auth, timeout=30)

    if args.cmd == "check":
        info = api.get("/v2/bot/info")
        print("bot:", info.status_code, info.json())
        print("quota:", api.get("/v2/bot/message/quota").json())
        print("used this month:", api.get("/v2/bot/message/quota/consumption").json())
        print("webhook:", api.get("/v2/bot/channel/webhook/endpoint").json())
        return 0 if info.status_code == 200 else 1

    r = api.post("/v2/bot/richmenu", json=richmenu_body())
    r.raise_for_status()
    menu_id = r.json()["richMenuId"]
    if args.placeholder:
        img, ctype = placeholder_png(), "image/png"
    else:
        img = open(args.image, "rb").read()
        ctype = "image/jpeg" if args.image.lower().endswith((".jpg", ".jpeg")) else "image/png"
    up = httpx.post(f"https://api-data.line.me/v2/bot/richmenu/{menu_id}/content", content=img,
                    headers={**auth, "Content-Type": ctype}, timeout=60)
    up.raise_for_status()
    api.post(f"/v2/bot/user/all/richmenu/{menu_id}").raise_for_status()
    print("rich menu set as default:", menu_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
