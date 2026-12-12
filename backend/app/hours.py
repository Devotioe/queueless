"""
hours.py —— 店家每週營業時間：格式檢查、「現在有沒有營業」、「下次幾點開」。全部用台灣時間（UTC+8）。

【資料格式】存在 Store.opening_hours（JSON 字串）；Python 裡是這樣的 dict：

    {"mon": [["11:00", "14:00"], ["17:00", "20:00"]],   # 一天可以有多段（午市 + 晚市）
     "tue": [["11:00", "14:00"]],
     "wed": [],                                          # 空的 = 這天公休
     ...,
     "sun": []}

- 時間是 "HH:MM"（24 小時制）。結束可以寫 "24:00" 代表午夜。
- 結束時間比開始早（例如 ["17:30", "01:00"]）代表「跨午夜」：營業到隔天凌晨 1 點，算在開始那一天的班表。
- 同一天的時間段不能重疊（頭尾剛好接上，例如 18:00–24:00 接隔天 00:00–02:00，會被當成同一段連續營業）。
- 沒有設定（None / 空字串）= 「沒有營業時間資料」→ 不限制點餐（舊資料庫、管理員新增的店家預設是這樣）。
  所有天都是空的 = 整週公休。
"""

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from app.clock import BUSINESS_TZ

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")  # 和 datetime.weekday() 的 0..6 對應
MAX_RANGES_PER_DAY = 4
_MINUTES_PER_DAY = 24 * 60


def to_minutes(text: str) -> int:
    """"HH:MM" → 當天第幾分鐘（0..1440）。格式不對丟 ValueError。"""
    if not isinstance(text, str) or len(text) != 5 or text[2] != ":" or not (text[:2] + text[3:]).isdigit():
        raise ValueError(f"時間格式要是 HH:MM，收到：{text!r}")
    hour, minute = int(text[:2]), int(text[3:])
    if minute > 59 or hour > 24 or (hour == 24 and minute != 0):
        raise ValueError(f"時間超出範圍：{text!r}")
    return hour * 60 + minute


def validate_hours(data: dict) -> dict[str, list[list[str]]]:
    """檢查並整理成標準格式（每一天都有、時間段照開始時間排序）。有問題丟 ValueError（訊息是繁中）。"""
    if not isinstance(data, dict):
        raise ValueError("營業時間要是 {mon: [...], tue: [...], ...} 的格式")
    unknown = set(data) - set(DAYS)
    if unknown:
        raise ValueError(f"不認得的星期：{', '.join(sorted(map(str, unknown)))}（只能用 {', '.join(DAYS)}）")
    result: dict[str, list[list[str]]] = {}
    for day in DAYS:
        ranges = data.get(day) or []
        if not isinstance(ranges, list):
            raise ValueError(f"{day} 要是時間段的清單")
        if len(ranges) > MAX_RANGES_PER_DAY:
            raise ValueError(f"{day} 最多 {MAX_RANGES_PER_DAY} 個時間段")
        cleaned: list[list[str]] = []
        for item in ranges:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise ValueError(f"{day} 的時間段要是 [開始, 結束]")
            start, end = to_minutes(item[0]), to_minutes(item[1])
            if start >= _MINUTES_PER_DAY:
                raise ValueError(f"{day} 的開始時間不能是 24:00")
            if start == end:
                raise ValueError(f"{day} 的 {item[0]}–{item[1]} 開始和結束一樣")
            cleaned.append([item[0], item[1]])
        cleaned.sort(key=lambda r: to_minutes(r[0]))
        result[day] = cleaned
    # 檢查重疊：把整週展開成「從週一 00:00 起算的分鐘」區間，跨午夜的接到下一天（週日的接回週一）
    spans = sorted(_week_spans(result))
    for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
        if s2 < e1:
            raise ValueError("同一天的營業時間段不能重疊")
    if spans and max(e for _, e in spans) - 7 * _MINUTES_PER_DAY > spans[0][0]:  # 週日跨午夜接到週一，不能蓋到週一的班
        raise ValueError("同一天的營業時間段不能重疊")
    return result


def _week_spans(hours: dict[str, list[list[str]]]) -> list[tuple[int, int]]:
    spans = []
    for index, day in enumerate(DAYS):
        for start_text, end_text in hours.get(day) or []:
            start, end = to_minutes(start_text), to_minutes(end_text)
            length = end - start if end > start else end + _MINUTES_PER_DAY - start
            base = index * _MINUTES_PER_DAY
            spans.append((base + start, base + start + length))
    return spans


def parse_hours(raw: str | None) -> dict[str, list[list[str]]] | None:
    """資料庫裡的 JSON 字串 → dict；沒有資料 / 壞掉的資料回傳 None（= 不限制）。"""
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return validate_hours(data)
    except (ValueError, TypeError):
        return None


def dump_hours(hours: dict) -> str:
    return json.dumps(validate_hours(hours), ensure_ascii=False, separators=(",", ":"))


@dataclass
class HoursStatus:
    has_hours: bool  # 有沒有營業時間資料
    open_now: bool  # 依營業時間，現在有沒有營業（沒有資料 = True）
    today_ranges: list[list[str]] = field(default_factory=list)  # 今天（台灣時間）的時間段，公休 = []
    closes_at: datetime | None = None  # 營業中：這一段營業幾點結束（UTC）
    next_open_at: datetime | None = None  # 休息中：下次開門的時間（UTC）；一週內都沒有 = None


def _intervals(hours: dict[str, list[list[str]]], local: datetime) -> list[tuple[datetime, datetime]]:
    """從昨天到未來 8 天，每個營業時間段的 (開始, 結束)（台灣時間），相接的會合併成一段。"""
    out: list[tuple[datetime, datetime]] = []
    today: date = local.date()
    for offset in range(-1, 9):
        day = today + timedelta(days=offset)
        midnight = datetime(day.year, day.month, day.day, tzinfo=BUSINESS_TZ)
        for start_text, end_text in hours.get(DAYS[day.weekday()]) or []:
            start, end = to_minutes(start_text), to_minutes(end_text)
            length = end - start if end > start else end + _MINUTES_PER_DAY - start
            begin = midnight + timedelta(minutes=start)
            out.append((begin, begin + timedelta(minutes=length)))
    out.sort()
    merged: list[tuple[datetime, datetime]] = []
    for begin, end in out:
        if merged and begin <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((begin, end))
    return merged


def hours_status(raw: str | None | dict, now: datetime) -> HoursStatus:
    """依營業時間算出「現在有沒有營業」。now 要有時區（用 app.clock.now()）。"""
    hours = validate_hours(raw) if isinstance(raw, dict) else parse_hours(raw)
    if hours is None:
        return HoursStatus(has_hours=False, open_now=True)
    local = now.astimezone(BUSINESS_TZ)
    today_ranges = hours[DAYS[local.date().weekday()]]
    for begin, end in _intervals(hours, local):
        if begin <= local < end:
            return HoursStatus(True, True, today_ranges, closes_at=end.astimezone(timezone.utc))
    upcoming = next((b for b, _ in _intervals(hours, local) if b > local), None)
    return HoursStatus(True, False, today_ranges, next_open_at=upcoming.astimezone(timezone.utc) if upcoming else None)
