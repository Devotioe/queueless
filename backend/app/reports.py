"""
reports.py —— 店家報表（今天 / 本月 / 本年）：營收、成本、盈餘、各品項銷售、時間序列。

【算什麼】只計「已取餐（picked_up）」的訂單：還在做、還沒取的不算營收；系統沒有取消訂單功能，
所以不會有「已取消」混進來。日期用訂單的「營業日 business_date」（台灣時間）。
【成本】用品項「目前設定的單位成本」× 銷售數量；改成本會連同歷史一起重算。
        沒設定成本的品項：營收照算，但不列入成本 / 盈餘 / 毛利率（畫面上會標「未設定成本」）。
【價格】用訂單明細當下存的單價（OrderItem.unit_price），之後改菜單價格不會動到舊訂單。
【資料在哪】全部只在這個後端自己的資料庫裡計算，這個檔案沒有任何對外網路呼叫。
"""

import calendar
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlmodel import Session, select

from app import config
from app.models import (
    MenuItem,
    Order,
    OrderItem,
    OrderStatus,
    ReportItem,
    ReportPoint,
    ReportTotals,
    StoreReport,
)
from app.services import BUSINESS_TZ, as_utc, business_date


def _period_range(period: str, value: str | None) -> tuple[str, str, date, date]:
    """回傳 (正規化後的 date 字串, 標準 period, 起日, 迄日)。"""
    today = date.fromisoformat(business_date())
    try:
        if period == "day":
            d = date.fromisoformat(value) if value else today
            return d.isoformat(), period, d, d
        if period == "month":
            y, m = (int(x) for x in value.split("-")) if value else (today.year, today.month)
            start = date(y, m, 1)
            end = date(y, m, calendar.monthrange(y, m)[1])
            return f"{y:04d}-{m:02d}", period, start, end
        if period == "year":
            y = int(value) if value else today.year
            return f"{y:04d}", period, date(y, 1, 1), date(y, 12, 31)
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="日期格式不正確")
    raise HTTPException(status_code=422, detail="period 只能是 day / month / year")


def build_report(session: Session, store_id: int, period: str, value: str | None) -> StoreReport:
    norm, period, start, end = _period_range(period, value)

    costs = {
        m.id: m.unit_cost for m in session.exec(select(MenuItem).where(MenuItem.store_id == store_id)).all()
    }
    rows = session.exec(
        select(
            Order.id, Order.business_date, Order.created_at,
            OrderItem.menu_item_id, OrderItem.name, OrderItem.unit_price, OrderItem.quantity,
        )
        .join(OrderItem, OrderItem.order_id == Order.id)
        .where(Order.store_id == store_id)
        .where(Order.status == OrderStatus.picked_up)
        .where(Order.business_date >= start.isoformat())
        .where(Order.business_date <= end.isoformat())
    ).all()

    # 時間序列的桶子：今天 = 24 小時、本月 = 每天、本年 = 12 個月
    if period == "day":
        labels = [f"{h:02d}" for h in range(24)]
    elif period == "month":
        labels = [f"{d:02d}" for d in range(1, end.day + 1)]
    else:
        labels = [f"{m:02d}" for m in range(1, 13)]
    series = {lb: {"orders": set(), "revenue": 0, "profit": 0} for lb in labels}

    order_ids: set[int] = set()
    revenue = cost = costed_revenue = uncosted_revenue = 0
    items: dict[int, dict] = {}
    for order_id, bdate, created_at, item_id, name, unit_price, qty in rows:
        line_rev = unit_price * qty
        unit_cost = costs.get(item_id)
        line_cost = unit_cost * qty if unit_cost is not None else None

        order_ids.add(order_id)
        revenue += line_rev
        if line_cost is None:
            uncosted_revenue += line_rev
        else:
            costed_revenue += line_rev
            cost += line_cost

        it = items.setdefault(item_id, {"name": name, "quantity": 0, "revenue": 0})
        it["name"] = name
        it["quantity"] += qty
        it["revenue"] += line_rev

        if period == "day":
            local = as_utc(created_at).astimezone(BUSINESS_TZ)
            label = f"{local.hour:02d}"
        elif period == "month":
            label = bdate[8:10]
        else:
            label = bdate[5:7]
        bucket = series[label]
        bucket["orders"].add(order_id)
        bucket["revenue"] += line_rev
        if line_cost is not None:
            bucket["profit"] += line_rev - line_cost

    report_items: list[ReportItem] = []
    uncosted_count = 0
    for item_id, it in items.items():
        unit_cost = costs.get(item_id)
        if unit_cost is None:
            uncosted_count += 1
        cost_total = unit_cost * it["quantity"] if unit_cost is not None else None
        report_items.append(
            ReportItem(
                menu_item_id=item_id, name=it["name"], quantity=it["quantity"], revenue=it["revenue"],
                unit_cost=unit_cost, cost=cost_total,
                profit=it["revenue"] - cost_total if cost_total is not None else None,
            )
        )
    report_items.sort(key=lambda r: (-r.revenue, r.name))

    profit = costed_revenue - cost
    return StoreReport(
        store_id=store_id, period=period, date=norm, start_date=start.isoformat(), end_date=end.isoformat(),
        totals=ReportTotals(
            order_count=len(order_ids), revenue=revenue, cost=cost, profit=profit,
            margin_pct=round(100 * profit / costed_revenue, 1) if costed_revenue else None,
            costed_revenue=costed_revenue, uncosted_revenue=uncosted_revenue,
        ),
        items=report_items,
        series=[
            ReportPoint(label=lb, orders=len(v["orders"]), revenue=v["revenue"], profit=v["profit"])
            for lb, v in series.items()
        ],
        uncosted_item_count=uncosted_count,
    )
