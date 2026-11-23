"""
services.py —— 放「商業邏輯」：怎麼估計等待時間、怎麼決定顏色、怎麼算點數。

把這些邏輯從路由（routers）抽出來，學生端和店家端都能共用，也比較好測試。

【預估等待時間怎麼算？】
  1. 現場排隊的等待（walk-up）：
       - 店家 30 分鐘內有手動設定 → 用店家的數字（店家最清楚）
       - 否則，有最近 30 分鐘的學生回報 → 取最近幾筆的平均
       - 都沒有 → 0（沒有資料）
  2. 預購單的等待：還沒做好的預購單數 × 每單製作分鐘
  3. 預估等待 = 1 + 2
  然後依 config.py 的門檻換成綠 / 黃 / 紅。
"""

from datetime import datetime, timedelta, timezone

from sqlmodel import Session, func, select

from app import config
from app.models import (
    ACTIVE_STATUSES,
    CrowdLevel,
    Order,
    OrderItemRead,
    OrderRead,
    OrderStatus,
    PointEntry,
    QueueReport,
    QueueReportRead,
    Store,
    StoreDetail,
    StoreRead,
    utc_now,
)


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite 讀回來的時間會「忘記」時區，這裡補回 UTC，才能跟現在時間比較。"""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def crowd_level(wait_minutes: int) -> CrowdLevel:
    """等待分鐘數 → 紅綠燈顏色（門檻在 config.py）。"""
    if wait_minutes < config.GREEN_MAX_MINUTES:
        return CrowdLevel.green
    if wait_minutes <= config.YELLOW_MAX_MINUTES:
        return CrowdLevel.yellow
    return CrowdLevel.red


def report_to_minutes(report: QueueReport) -> float:
    """一筆回報換算成等待分鐘：有填分鐘就直接用，只填人數就用人數換算。"""
    if report.wait_minutes is not None:
        return report.wait_minutes
    return (report.queue_length or 0) * config.MINUTES_PER_PERSON_IN_LINE


def recent_reports(session: Session, store_id: int, limit: int | None = None) -> list[QueueReport]:
    """最近 REPORT_WINDOW_MINUTES 分鐘內的回報，新的在前面。"""
    since = utc_now() - timedelta(minutes=config.REPORT_WINDOW_MINUTES)
    statement = (
        select(QueueReport)
        .where(QueueReport.store_id == store_id)
        .where(QueueReport.created_at >= since)
        .order_by(QueueReport.created_at.desc())
    )
    if limit:
        statement = statement.limit(limit)
    return list(session.exec(statement).all())


def count_active_orders(session: Session, store_id: int) -> int:
    """這家店還沒做好的預購單數量（pending + preparing）。"""
    # 等同於 SQL：SELECT COUNT(*) FROM order WHERE store_id = ? AND status IN (...)
    statement = (
        select(func.count())
        .select_from(Order)
        .where(Order.store_id == store_id)
        .where(Order.status.in_(ACTIVE_STATUSES))
    )
    return session.exec(statement).one()


def store_to_read(session: Session, store: Store) -> StoreRead:
    """把資料庫裡的 Store 轉成 StoreRead，並算出預估等待時間和顏色。"""
    reports = recent_reports(session, store.id)
    pending_orders = count_active_orders(session, store.id)

    # ---- 1. 現場排隊的等待 ----
    manual_at = as_utc(store.manual_wait_updated_at)
    manual_fresh = (
        store.manual_wait_minutes is not None
        and manual_at is not None
        and utc_now() - manual_at <= timedelta(minutes=config.STORE_MANUAL_WAIT_VALID_MINUTES)
    )
    if manual_fresh:
        walk_up, source = float(store.manual_wait_minutes), "store"
    elif reports:
        latest = reports[: config.REPORT_AVERAGE_COUNT]
        walk_up, source = sum(report_to_minutes(r) for r in latest) / len(latest), "reports"
    else:
        walk_up, source = 0.0, "none"

    # ---- 2. 預購單的等待 ----
    order_wait = pending_orders * store.avg_prep_minutes
    if source == "none" and pending_orders:
        source = "orders"

    wait = round(walk_up + order_wait)
    return StoreRead(
        id=store.id,
        name=store.name,
        category=store.category,
        tags=[t.strip() for t in store.tags.split(",") if t.strip()],
        building=store.building,
        latitude=store.latitude,
        longitude=store.longitude,
        description=store.description,
        is_open=store.is_open,
        estimated_wait_minutes=wait,
        crowd_level=crowd_level(wait),
        wait_source=source,
        recent_report_count=len(reports),
        pending_order_count=pending_orders,
        last_report_at=as_utc(reports[0].created_at) if reports else None,
    )


def report_to_read(report: QueueReport) -> QueueReportRead:
    return QueueReportRead(
        id=report.id,
        store_id=report.store_id,
        queue_length=report.queue_length,
        wait_minutes=report.wait_minutes,
        ticket_number=report.ticket_number,
        created_at=as_utc(report.created_at),
    )


def store_to_detail(session: Session, store: Store) -> StoreDetail:
    """店家詳細頁 = StoreRead 的所有欄位 + 最近 10 筆回報。"""
    base = store_to_read(session, store)
    return StoreDetail(
        **base.model_dump(),
        recent_reports=[report_to_read(r) for r in recent_reports(session, store.id, limit=10)],
    )


def points_balance(session: Session, student_id: str) -> int:
    """點數餘額 = 帳本裡這位學生所有 delta 的加總。"""
    statement = select(func.coalesce(func.sum(PointEntry.delta), 0)).where(PointEntry.student_id == student_id)
    return session.exec(statement).one()


def can_earn_points(session: Session, student_id: str, store_id: int) -> bool:
    """冷卻時間內，同一位學生對同一家店已經拿過點數了嗎？沒拿過才能再拿。"""
    since = utc_now() - timedelta(minutes=config.REPORT_COOLDOWN_MINUTES)
    statement = (
        select(func.count())
        .select_from(QueueReport)
        .where(QueueReport.student_id == student_id)
        .where(QueueReport.store_id == store_id)
        .where(QueueReport.points_awarded > 0)
        .where(QueueReport.created_at >= since)
    )
    return session.exec(statement).one() == 0


def order_to_read(session: Session, order: Order) -> OrderRead:
    """把 Order 轉成 API 回應格式，並算出前面還有幾張單、要等多久。"""
    store = session.get(Store, order.store_id)

    if order.status in ACTIVE_STATUSES:
        # 同一家店、還沒做好、而且比我早下單（id 比我小）的預購單數量
        statement = (
            select(func.count())
            .select_from(Order)
            .where(Order.store_id == order.store_id)
            .where(Order.status.in_(ACTIVE_STATUSES))
            .where(Order.id < order.id)
        )
        ahead = session.exec(statement).one()
        wait = (ahead + 1) * store.avg_prep_minutes
    else:
        ahead, wait = 0, 0  # ready 或 picked_up：不用再等了

    return OrderRead(
        id=order.id,
        store_id=order.store_id,
        store_name=store.name if store else "",
        student_id=order.student_id,
        status=OrderStatus(order.status),
        total_price=order.total_price,
        items=[
            OrderItemRead(
                menu_item_id=i.menu_item_id, name=i.name, unit_price=i.unit_price, quantity=i.quantity
            )
            for i in order.items
        ],
        created_at=as_utc(order.created_at),
        updated_at=as_utc(order.updated_at),
        orders_ahead=ahead,
        estimated_wait_minutes=wait,
    )
