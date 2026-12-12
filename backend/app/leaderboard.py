"""
leaderboard.py —— 學生端新「首頁」的本週人氣榜（頒獎台 + Top 10）。

排名完全用真實訂單：本週「已做好（ready）」或「已取餐（picked_up）」訂單裡，每個品項被點的份數（quantity 加總）。
沒有投票，所以畫面上寫「N 份」。

【一週怎麼算】每週一 12:00（台灣時間）重新結算：
  週期 = 最近一次週一 12:00 ≤ 現在 < 下一次週一 12:00，用訂單的下單時間 created_at 判斷。
  例：週一 11:59 還算上一週；週一 12:00 起是新的一週。

【食物 / 飲料】
  - 飲料類店家（category = 飲料，例如 龍角、50嵐、得正）的所有品項 → 飲料
  - 其他店家裡像飲料的品項（咖啡、奶茶、烏龍茶…用名稱關鍵字判斷）→ 飲料，例如 小廢墟咖啡館的拿鐵、米樂的烏龍茶
  - 其餘 → 食物
被管理員隱藏的店家不列入。
"""

from datetime import datetime, timedelta, timezone
from typing import Literal

from sqlmodel import Session, select

from app import clock
from app.models import MenuItem, Order, OrderItem, OrderStatus, Store
from app.services import BUSINESS_TZ, as_utc

WEEK_RESET_HOUR = 12  # 週一 12:00（台灣時間）

DRINK_STORE_CATEGORIES = {"飲料"}
# 名稱含這些字的品項算飲料（只看非飲料類店家；「茶葉蛋」之類目前沒有）
DRINK_KEYWORDS = ("咖啡", "拿鐵", "奶茶", "烏龍茶", "紅茶", "綠茶", "青茶", "果汁", "豆漿", "鮮奶茶", "可可", "冰沙")
# 名稱含這些字的不算飲料（避免誤判）
DRINK_EXCLUDE = ("蛋糕",)

COUNTED_STATUSES = (OrderStatus.ready, OrderStatus.picked_up)


def week_window(now: datetime | None = None) -> tuple[datetime, datetime]:
    """回傳 (本週開始, 本週結束)，都是台灣時間、週一 12:00。"""
    local = (now or clock.now()).astimezone(BUSINESS_TZ)
    monday = (local - timedelta(days=local.weekday())).replace(hour=WEEK_RESET_HOUR, minute=0, second=0, microsecond=0)
    if local < monday:  # 週一 12:00 之前 → 還是上一週
        monday -= timedelta(days=7)
    return monday, monday + timedelta(days=7)


def is_drink(store_category: str, item_name: str) -> bool:
    if store_category in DRINK_STORE_CATEGORIES:
        return True
    if any(x in item_name for x in DRINK_EXCLUDE):
        return False
    return any(k in item_name for k in DRINK_KEYWORDS)


def leaderboard(session: Session, kind: Literal["food", "drink"] = "food", limit: int = 10,
                now: datetime | None = None) -> dict:
    start, end = week_window(now)
    start_utc = start.astimezone(timezone.utc)
    end_utc = end.astimezone(timezone.utc)

    rows = session.exec(
        select(Order, OrderItem, Store, MenuItem)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .join(Store, Store.id == Order.store_id)
        .join(MenuItem, MenuItem.id == OrderItem.menu_item_id, isouter=True)
        .where(Order.status.in_(COUNTED_STATUSES))  # type: ignore[attr-defined]
        .where(Store.is_hidden == False)  # noqa: E712
    ).all()

    tally: dict[tuple[int, str], dict] = {}
    totals = {"food": 0, "drink": 0}
    order_ids: set[int] = set()
    students: set[str] = set()
    for order, item, store, menu_item in rows:
        created = as_utc(order.created_at)
        if created is None or not (start_utc <= created < end_utc):
            continue
        name = menu_item.name if menu_item is not None else item.name
        k = "drink" if is_drink(store.category, name) else "food"
        totals[k] += item.quantity
        order_ids.add(order.id)
        if order.phone:
            students.add(order.phone)
        if k != kind:
            continue
        key = (store.id, name)
        entry = tally.setdefault(key, {
            "menu_item_id": item.menu_item_id, "item_name": name, "store_id": store.id,
            "store_name": store.name, "store_category": store.category, "servings": 0, "order_count": 0,
        })
        entry["servings"] += item.quantity
        entry["order_count"] += 1

    ranked = sorted(tally.values(), key=lambda e: (-e["servings"], -e["order_count"], e["store_id"], e["item_name"]))
    entries = [{"rank": i, **e} for i, e in enumerate(ranked[:limit], start=1)]
    return {
        "kind": kind,
        "week_start": start.isoformat(),
        "week_end": end.isoformat(),
        "next_reset_at": end.isoformat(),
        "total_servings": totals[kind],
        "total_servings_all": totals["food"] + totals["drink"],
        "total_orders": len(order_ids),
        "distinct_students": len(students),
        "entries": entries,
    }
