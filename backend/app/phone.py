"""
phone.py —— 台灣手機號碼的正規化、驗證、遮罩。

接受的寫法（會先去掉空格和連字號）：
  0912345678、0912-345-678、0912 345 678、+886912345678、886912345678
一律存成 10 碼：09 開頭再加 8 個數字。
"""

import re

from fastapi import HTTPException

# 正規化之後必須是這個格式
PHONE_RE = re.compile(r"^09\d{8}$")
INVALID_PHONE_MSG = "請輸入正確的台灣手機號碼（例如 0912-345-678）"
MISSING_PHONE_MSG = "請先輸入手機號碼"
MISSING_NAME_MSG = "請先輸入姓名"
NAME_TOO_LONG_MSG = "姓名請在 30 個字以內"


def normalize_phone(raw: str | None, *, required: bool = False) -> str | None:
    """把各種寫法收成 09xxxxxxxx；空白且非必填就回 None；格式不對就 422。"""
    if raw is None or not str(raw).strip():
        if required:
            raise HTTPException(status_code=422, detail=MISSING_PHONE_MSG)
        return None
    digits = re.sub(r"[\s\-()]+", "", str(raw).strip())
    if digits.startswith("+886"):
        digits = "0" + digits[4:]
    elif digits.startswith("886"):
        digits = "0" + digits[3:]
    if not PHONE_RE.fullmatch(digits):
        raise HTTPException(status_code=422, detail=INVALID_PHONE_MSG)
    return digits


def normalize_name(raw: str | None, *, required: bool = False) -> str | None:
    name = (raw or "").strip()
    if not name:
        if required:
            raise HTTPException(status_code=422, detail=MISSING_NAME_MSG)
        return None
    if len(name) > 30:
        raise HTTPException(status_code=422, detail=NAME_TOO_LONG_MSG)
    return name


def mask_phone(phone: str | None) -> str | None:
    """店家看板用：0912345678 → 0912-***-678。"""
    if not phone:
        return None
    return f"{phone[:4]}-***-{phone[7:]}"


def format_phone(phone: str | None) -> str | None:
    """完整顯示：0912345678 → 0912-345-678。"""
    if not phone:
        return None
    return f"{phone[:4]}-{phone[4:7]}-{phone[7:]}"
