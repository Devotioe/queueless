"""
clock.py —— 後端「現在幾點」的唯一來源（營業時間、訂單時間、榜單週期、推薦時段都用這裡）。

平常就是系統時間。Demo / 測試時可以用環境變數假裝現在是別的時間，例如晚上報告時讓店家都在營業：

    QUEUELESS_FAKE_NOW="2026-12-14 12:10"    # 台灣時間（也可以寫 2026-12-14T12:10 或 2026-12-14 12:10:30）
    QUEUELESS_FAKE_FREEZE=1                  # 選填：時間停在那一刻不走（預設是從那一刻開始照常流動）

假的時間是「啟動時的真實時間 + 固定差距」，所以不會倒退，等待時間、取餐預估這些依賴「經過幾分鐘」的計算也照常運作。
demo.py 的 `--fake-now "2026-12-14 12:10"` 會幫你設好這個環境變數（後端和範例資料腳本用同一個假時間）。
"""

import os
from datetime import datetime, timedelta, timezone

from app import config

BUSINESS_TZ = timezone(timedelta(hours=config.BUSINESS_UTC_OFFSET_HOURS))

ENV_FAKE_NOW = "QUEUELESS_FAKE_NOW"
ENV_FAKE_FREEZE = "QUEUELESS_FAKE_FREEZE"
# demo.py 啟動時記下的真實時間（epoch 秒）：範例資料腳本和後端是不同的程序、啟動時間差幾十秒，
# 都用同一個起點算，兩邊的「現在」才會一致。沒設就用這個程序第一次讀時鐘的時間。
ENV_FAKE_ANCHOR = "QUEUELESS_FAKE_ANCHOR"

# (設定字串, 凍結?) → 假時間比真實時間「多」多少（凍結時改存固定時刻）
_cache: tuple[tuple[str, bool], timedelta | datetime] | None = None
_override: tuple[str | None, bool] | None = None  # 測試用：set_fake_now() 設定的值，優先於環境變數


def parse_fake_now(text: str) -> datetime:
    """把 "2026-12-14 12:10" 這類字串（台灣時間）轉成 UTC 的 datetime；格式錯誤丟 ValueError。"""
    raw = text.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            local = datetime.strptime(raw, fmt).replace(tzinfo=BUSINESS_TZ)
            return local.astimezone(timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"{ENV_FAKE_NOW} 格式要像 '2026-12-14 12:10'（台灣時間），收到：{text!r}")


def _settings() -> tuple[str | None, bool]:
    if _override is not None:
        return _override
    text = os.getenv(ENV_FAKE_NOW, "").strip()
    freeze = os.getenv(ENV_FAKE_FREEZE, "").strip().lower() in ("1", "true", "yes", "on")
    return (text or None), freeze


def set_fake_now(text: str | None, freeze: bool = True) -> None:
    """（測試用）直接指定假時間；傳 None 就恢復成讀環境變數。"""
    global _override, _cache
    _override = (text, freeze) if text else None
    _cache = None


def real_now() -> datetime:
    return datetime.now(timezone.utc)


def now() -> datetime:
    """現在的時間（UTC，有時區）。有設定假時間就回傳假的。"""
    global _cache
    text, freeze = _settings()
    if not text:
        return real_now()
    key = (text, freeze)
    if _cache is None or _cache[0] != key:
        fake = parse_fake_now(text)
        anchor = real_now()
        if _override is None and os.getenv(ENV_FAKE_ANCHOR, "").strip():
            try:
                anchor = datetime.fromtimestamp(float(os.environ[ENV_FAKE_ANCHOR]), timezone.utc)
            except ValueError:
                pass
        _cache = (key, fake if freeze else fake - anchor)
    value = _cache[1]
    return value if isinstance(value, datetime) else real_now() + value


def local_now() -> datetime:
    """現在的台灣時間（UTC+8）。"""
    return now().astimezone(BUSINESS_TZ)


def fake_now_text() -> str | None:
    """目前有設定假時間就回傳設定字串（給 demo.py / API 顯示），沒有就 None。"""
    text, _ = _settings()
    return text


def is_fake() -> bool:
    return fake_now_text() is not None
