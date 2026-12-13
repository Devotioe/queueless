"""
services.py —— 放「商業邏輯」：取餐號碼、等待時間、紅綠燈、點數、取餐後回饋。

把這些邏輯從路由（routers）抽出來，學生端和店家端都能共用，也比較好測試。

【預估等待時間怎麼算？（像麥當勞，系統知道整個佇列）】
  1. 還沒做好的訂單 = 這家店「已下單 + 製作中」的訂單（線上預購 + 現場櫃台，同一組號碼）
  2. 每張單的製餐分鐘 = Σ（品項的製餐時間 × 份數）
     系統預估：品項的製餐時間 = 店家在「品項設定」設的預設製餐時間 → 沒設就用該品項近 30 天實際平均 → 都沒有就用 5 分
     過去實際平均：品項的製餐時間 = 該品項近 30 天實際平均 → 沒有就用預設製餐時間 → 都沒有就用 5 分
     製作中的訂單會扣掉已經做了多久（最少留 1 分鐘）
  3. 系統預估等待 = 還沒做好的每一張單的製餐分鐘「加總」 → 依 config.py 的門檻換成綠 / 黃 / 紅
     ⚠️ 紅綠燈「只」看號碼佇列和品項製餐時間，不使用任何學生回報 / 回饋。
     （店家層級的「每單分鐘」設定和「最近實際時間微調」已移除。）

【個別訂單】前面還有幾張單、大約再幾分鐘、預計幾點做好。
  學生取餐後回饋「比預估早 / 晚幾分鐘」，累積夠多筆之後，會用中位數校正「個別訂單的預計完成時間」
  （例如這家店通常比預估晚 2 分鐘，就把預計時間往後 2 分鐘），但不會改變紅綠燈。
"""

from datetime import datetime, timedelta, timezone
from statistics import median

from fastapi import HTTPException
from sqlmodel import Session, func, select

from app import clock, config
from app.hours import HoursStatus, hours_status, parse_hours
from app.phone import mask_phone
from app.models import (
    ACTIVE_STATUSES,
    NEXT_STATUS,
    CrowdLevel,
    FeedbackStats,
    MenuItem,
    Order,
    OrderFeedback,
    OrderItem,
    OrderItemCreate,
    OrderItemRead,
    OrderRead,
    OrderSource,
    OrderStatus,
    PointEntry,
    Store,
    StoreAdmin,
    StoreDetail,
    StoreRead,
    utc_now,
)

BUSINESS_TZ = clock.BUSINESS_TZ


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite 讀回來的時間會「忘記」時區，這裡補回 UTC，才能跟現在時間比較。"""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def business_date(now: datetime | None = None) -> str:
    """營業日（台灣時間的日期字串），取餐號碼每天從 1 開始。"""
    return (now or utc_now()).astimezone(BUSINESS_TZ).date().isoformat()


def crowd_level(wait_minutes: int) -> CrowdLevel:
    """等待分鐘數 → 紅綠燈顏色（門檻在 config.py）。"""
    if wait_minutes < config.GREEN_MAX_MINUTES:
        return CrowdLevel.green
    if wait_minutes <= config.YELLOW_MAX_MINUTES:
        return CrowdLevel.yellow
    return CrowdLevel.red


# ---------------------------------------------------------------------------
# 佇列與每單製作時間
# ---------------------------------------------------------------------------


def active_orders(session: Session, store_id: int) -> list[Order]:
    """這家店還沒做好的訂單（已下單 + 製作中），先下單的在前面。"""
    statement = (
        select(Order)
        .where(Order.store_id == store_id)
        .where(Order.status.in_(ACTIVE_STATUSES))
        .order_by(Order.id)
    )
    return list(session.exec(statement).all())


def ready_numbers(session: Session, store_id: int) -> list[int]:
    """可取餐（叫號中）的號碼。"""
    statement = (
        select(Order.pickup_number)
        .where(Order.store_id == store_id)
        .where(Order.status == OrderStatus.ready)
        .order_by(Order.ready_at, Order.id)
    )
    return list(session.exec(statement).all())


# ---------------------------------------------------------------------------
# 品項製餐時間 → 每一張訂單的製餐分鐘
# ---------------------------------------------------------------------------


class PrepBasis:
    """這家店每個品項的兩種製餐時間（分鐘 / 份）：系統預估用、過去實際平均用。"""

    def __init__(self, session: Session, store_id: int):
        defaults = {
            item_id: default
            for item_id, default in session.exec(
                select(MenuItem.id, MenuItem.default_prep_minutes).where(MenuItem.store_id == store_id)
            ).all()
        }
        averages = {item_id: avg for item_id, (avg, _) in item_prep_averages_30d(session, store_id).items()}
        fallback = float(config.FALLBACK_ITEM_PREP_MINUTES)
        self.system: dict[int, float] = {}
        self.actual: dict[int, float] = {}
        for item_id, default in defaults.items():
            avg = averages.get(item_id)
            d = float(default) if default is not None else None
            self.system[item_id] = d if d is not None else (avg if avg is not None else fallback)
            self.actual[item_id] = avg if avg is not None else (d if d is not None else fallback)
        self.fallback = fallback


def order_prep_minutes(order: Order, basis: dict[int, float], fallback: float) -> float:
    """一張訂單的製餐分鐘 = Σ（品項的製餐時間 × 份數）。沒有明細的訂單用 fallback。"""
    if not order.items:
        return fallback
    return sum(basis.get(line.menu_item_id, fallback) * line.quantity for line in order.items)


def remaining_prep_minutes(order: Order, basis: dict[int, float], fallback: float) -> float:
    """
    這張還沒做好的訂單「還要做幾分鐘」：
      已下單 → 整張單的製餐分鐘；製作中 → 扣掉開始製作後已經過的時間（最少留 1 分鐘）。
    """
    minutes = order_prep_minutes(order, basis, fallback)
    if order.status == OrderStatus.preparing and order.started_at:
        elapsed = (utc_now() - as_utc(order.started_at)).total_seconds() / 60
        minutes = max(1.0, minutes - elapsed)
    return minutes


PREP_AVERAGE_DAYS = 30


def item_prep_averages_30d(session: Session, store_id: int) -> dict[int, tuple[float | None, int]]:
    """
    每個品項「過去 30 天實際平均出餐時間」（分鐘，一位小數）與樣本數。

    【時間區間】從「店家接單、開始製作」（started_at）到「做好了」（ready_at）。
      不算到「已取餐」：學生晚來拿會把數字拉長，那不是製餐時間。
      很舊的資料若沒有 started_at，改用下單時間 created_at。
    【每一份】一張訂單的製餐分鐘 = Σ（品項 × 份數），所以平均要是「每一份」的時間：
      把整張單的時間依份數比例分給每個品項，再除以該品項份數。
      例：牛肉麵 1 份 + 紅油抄手 1 份共 6 分 → 各算 3 分；牛肉麵 2 份共 6 分 → 每份 3 分。
    【只算】有做好時間、且做好時間在最近 30 天內的訂單；超過 3 小時的異常值略過。
    """
    since = utc_now() - timedelta(days=PREP_AVERAGE_DAYS)
    orders = session.exec(
        select(Order)
        .where(Order.store_id == store_id)
        .where(Order.ready_at.is_not(None))
        .where(Order.ready_at >= since)
    ).all()
    samples: dict[int, list[float]] = {}
    for order in orders:
        start = as_utc(order.started_at) or as_utc(order.created_at)
        minutes = (as_utc(order.ready_at) - start).total_seconds() / 60
        if minutes <= 0 or minutes > 180:
            continue
        total_qty = sum(line.quantity for line in order.items)
        if total_qty <= 0:
            continue
        per_serving = minutes / total_qty
        for item_id in {line.menu_item_id for line in order.items}:
            samples.setdefault(item_id, []).append(per_serving)
    result: dict[int, tuple[float | None, int]] = {}
    for item_id, values in samples.items():
        result[item_id] = (round(sum(values) / len(values), 1), len(values))
    return result


def queue_wait_minutes(orders: list[Order], basis: dict[int, float], fallback: float) -> float:
    """一串還沒做好的訂單還要做幾分鐘 = 每張單「剩下的製餐分鐘」加總。"""
    return sum(remaining_prep_minutes(o, basis, fallback) for o in orders)


PAST_AVG_MIN_SAMPLES = 3


def past_avg_wait_min(session: Session, store_id: int) -> int | None:
    """
    這家店「過去平均」實際等待分鐘：近 30 天已做好的訂單，從下單（created_at）到做好（ready_at）的平均，四捨五入。
    學生實際等的是「下單到可以取餐」，所以從下單算起（含排隊），不是只算製餐時間。
    超過 3 小時或不是正數的異常值略過；有效訂單少於 3 張就回傳 None（學生端不顯示）。
    """
    since = utc_now() - timedelta(days=PREP_AVERAGE_DAYS)
    rows = session.exec(
        select(Order.created_at, Order.ready_at)
        .where(Order.store_id == store_id)
        .where(Order.ready_at.is_not(None))
        .where(Order.ready_at >= since)
    ).all()
    values = []
    for created, ready in rows:
        minutes = (as_utc(ready) - as_utc(created)).total_seconds() / 60
        if 0 < minutes <= 180:
            values.append(minutes)
    if len(values) < PAST_AVG_MIN_SAMPLES:
        return None
    return round(sum(values) / len(values))


def store_to_read(session: Session, store: Store) -> StoreRead:
    """
    把資料庫裡的 Store 轉成 StoreRead。
    系統預估（estimated_wait_minutes）= 還沒做好的每一張單「剩下的製餐分鐘」加總，用品項的預設製餐時間。
    過去實際平均（actual_avg_wait_minutes）= 同樣的加總，但用品項近 30 天的實際平均。
    """
    orders = active_orders(session, store.id)
    basis = PrepBasis(session, store.id)
    system = round(queue_wait_minutes(orders, basis.system, basis.fallback))
    actual = round(queue_wait_minutes(orders, basis.actual, basis.fallback))
    now = clock.now()
    hours = hours_status(store.opening_hours, now)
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
        estimated_wait_minutes=system,
        actual_avg_wait_minutes=actual,
        past_avg_wait_min=past_avg_wait_min(session, store.id),
        crowd_level=crowd_level(system),
        active_order_count=len(orders),
        rating=store.rating,
        rating_count=store.rating_count,
        ratings_as_of=store.ratings_as_of,
        open_now=store.is_open and hours.open_now,
        closed_reason=None if (store.is_open and hours.open_now) else ("paused" if not store.is_open else "hours"),
        has_hours=hours.has_hours,
        opening_hours=parse_hours(store.opening_hours),
        today_ranges=hours.today_ranges,
        closes_at=hours.closes_at,
        next_open_at=hours.next_open_at,
        hours_verified=store.hours_verified,
        hours_source=store.hours_source,
        hours_note=store.hours_note,
        server_now=now,
    )


def store_to_detail(session: Session, store: Store) -> StoreDetail:
    base = store_to_read(session, store)
    return StoreDetail(
        **base.model_dump(),
        now_calling=ready_numbers(session, store.id),
        preparing_numbers=[o.pickup_number for o in active_orders(session, store.id)],
    )


# ---------------------------------------------------------------------------
# 取餐後回饋（比預估早 / 晚幾分鐘）→ 只校正 ETA、給店家看準確度
# ---------------------------------------------------------------------------


def recent_feedback(session: Session, store_id: int) -> list[OrderFeedback]:
    since = utc_now() - timedelta(minutes=config.FEEDBACK_WINDOW_MINUTES)
    statement = (
        select(OrderFeedback)
        .where(OrderFeedback.store_id == store_id)
        .where(OrderFeedback.skipped == False)  # noqa: E712 略過的回報不列入校正
        .where(OrderFeedback.created_at >= since)
        .order_by(OrderFeedback.created_at.desc())
        .limit(config.FEEDBACK_MAX_SAMPLES)
    )
    return list(session.exec(statement).all())


def eta_adjust_minutes(session: Session, store_id: int) -> int:
    """回饋夠多筆時，用中位數校正預計完成時間（限制 ±FEEDBACK_MAX_ADJUST_MINUTES）。"""
    deltas = [f.delta_minutes for f in recent_feedback(session, store_id)]
    if len(deltas) < config.FEEDBACK_MIN_SAMPLES:
        return 0
    limit = config.FEEDBACK_MAX_ADJUST_MINUTES
    return int(max(-limit, min(limit, round(median(deltas)))))


def feedback_stats(session: Session, store_id: int) -> FeedbackStats:
    deltas = [f.delta_minutes for f in recent_feedback(session, store_id)]
    n = len(deltas)
    return FeedbackStats(
        count=n,
        average_delta_minutes=round(sum(deltas) / n, 1) if n else None,
        within_2_minutes_pct=round(100 * sum(1 for d in deltas if abs(d) <= 2) / n) if n else None,
        earlier_count=sum(1 for d in deltas if d < 0),
        on_time_count=sum(1 for d in deltas if d == 0),
        later_count=sum(1 for d in deltas if d > 0),
        eta_adjust_minutes=eta_adjust_minutes(session, store_id),
    )


def store_to_admin(session: Session, store: Store) -> StoreAdmin:
    base = store_to_read(session, store)
    return StoreAdmin(**base.model_dump(), feedback=feedback_stats(session, store.id))


# ---------------------------------------------------------------------------
# 個別訂單
# ---------------------------------------------------------------------------


def estimate_for_order(session: Session, order: Order, store: Store) -> tuple[int, int, int]:
    """
    回傳 (前面還有幾張單, 系統預估再幾分鐘做好, 過去實際平均再幾分鐘做好)。已做好的訂單回傳 (0, 0, 0)。
    系統預估 = 前面每一張單 + 我這張的「剩下的製餐分鐘」（用品項預設製餐時間）+ 學生回饋校正。
    過去實際平均 = 同樣算法，但用品項近 30 天實際平均（一樣加上回饋校正，兩者才能直接比較）。
    """
    if order.status not in ACTIVE_STATUSES:
        return 0, 0, 0
    # 同一家店、還沒做好、而且比我早下單（id 比我小）的訂單——線上和櫃台一起算（先來先做）
    ahead_orders = list(session.exec(
        select(Order)
        .where(Order.store_id == order.store_id)
        .where(Order.status.in_(ACTIVE_STATUSES))
        .where(Order.id < order.id)
    ).all())
    basis = PrepBasis(session, store.id)
    adjust = eta_adjust_minutes(session, store.id)
    queue = ahead_orders + [order]

    def total(b: dict[int, float]) -> int:
        return max(1, round(queue_wait_minutes(queue, b, basis.fallback)) + adjust)

    return len(ahead_orders), total(basis.system), total(basis.actual)


def order_points(session: Session, order_id: int) -> int:
    return session.exec(
        select(func.coalesce(func.sum(PointEntry.delta), 0)).where(PointEntry.order_id == order_id)
    ).one()


def order_to_read(session: Session, order: Order) -> OrderRead:
    """把 Order 轉成 API 回應格式，並算出前面還有幾張單、要等多久、預計幾點好。"""
    store = session.get(Store, order.store_id)
    ahead, wait, actual_wait = estimate_for_order(session, order, store)
    feedback = session.exec(select(OrderFeedback).where(OrderFeedback.order_id == order.id)).first()
    return OrderRead(
        id=order.id,
        store_id=order.store_id,
        store_name=store.name if store else "",
        source=OrderSource(order.source),
        pickup_number=order.pickup_number,
        business_date=order.business_date,
        customer_name=order.customer_name,
        phone_masked=mask_phone(order.phone),
        has_phone=bool(order.phone),
        status=OrderStatus(order.status),
        total_price=order.total_price,
        items=[
            OrderItemRead(menu_item_id=i.menu_item_id, name=i.name, unit_price=i.unit_price, quantity=i.quantity)
            for i in order.items
        ],
        created_at=as_utc(order.created_at),
        updated_at=as_utc(order.updated_at),
        started_at=as_utc(order.started_at),
        ready_at=as_utc(order.ready_at),
        picked_up_at=as_utc(order.picked_up_at),
        orders_ahead=ahead,
        estimated_wait_minutes=wait,
        actual_avg_wait_minutes=actual_wait,
        estimated_ready_at=utc_now() + timedelta(minutes=wait) if order.status in ACTIVE_STATUSES else None,
        initial_wait_minutes=order.initial_wait_minutes,
        initial_estimated_ready_at=as_utc(order.initial_estimated_ready_at),
        points_awarded=order_points(session, order.id),
        feedback_delta_minutes=None if (feedback is None or feedback.skipped) else feedback.delta_minutes,
        feedback_skipped=bool(feedback and feedback.skipped),
        can_give_feedback=order.status == OrderStatus.picked_up and feedback is None,
        can_confirm_pickup=order.status == OrderStatus.ready,
    )


def next_pickup_number(session: Session, store_id: int, date: str) -> int:
    """這家店今天的下一個取餐號碼（線上和櫃台共用）。"""
    current = session.exec(
        select(func.max(Order.pickup_number)).where(Order.store_id == store_id).where(Order.business_date == date)
    ).one()
    return (current or 0) + 1


WEEKDAY_ZH = "一二三四五六日"
WEEKDAY_EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def describe_time(moment: datetime, now: datetime) -> tuple[str, str]:
    """把一個時間點說成 (中文, 英文)：今天 17:00 / 明天 11:30 / 週一 11:30（台灣時間）。"""
    local, today = moment.astimezone(BUSINESS_TZ), now.astimezone(BUSINESS_TZ).date()
    clock_text = local.strftime("%H:%M")
    delta = (local.date() - today).days
    if delta == 0:
        return f"今天 {clock_text}", f"today {clock_text}"
    if delta == 1:
        return f"明天 {clock_text}", f"tomorrow {clock_text}"
    return f"週{WEEKDAY_ZH[local.weekday()]} {clock_text}", f"{WEEKDAY_EN[local.weekday()]} {clock_text}"


def closed_error(code: str, zh: str, en: str, store: Store, **extra) -> HTTPException:
    """409 的詳細內容是物件：message（繁中，舊前端直接顯示）、message_zh、message_en、code 讓前端自己選語言。"""
    detail = {"code": code, "message": zh, "message_zh": zh, "message_en": en, "store_id": store.id, **extra}
    return HTTPException(status_code=409, detail=detail)


def check_store_accepting(store: Store, now: datetime, hours: HoursStatus, check_hours: bool) -> None:
    """店家暫停接單 / 不在營業時間就丟 409。check_hours=False 時只看暫停開關（店家自己的櫃台點餐）。"""
    if not store.is_open:
        raise closed_error(
            "store_paused",
            f"「{store.name}」目前暫停接單，無法下單。",
            f"{store.name} has paused taking orders, so you can't order right now.",
            store,
        )
    if check_hours and not hours.open_now:
        if hours.next_open_at:
            nxt_zh, nxt_en = describe_time(hours.next_open_at, now)
            zh = f"「{store.name}」目前休息中，無法下單。下次營業：{nxt_zh}。"
            en = f"{store.name} is closed right now, so you can't order. Next opens {nxt_en}."
        else:
            zh = f"「{store.name}」目前休息中，無法下單。"
            en = f"{store.name} is closed right now, so you can't order."
        raise closed_error(
            "store_closed", zh, en, store,
            next_open_at=hours.next_open_at.isoformat() if hours.next_open_at else None,
        )


def create_order(
    session: Session,
    store: Store,
    source: OrderSource,
    customer_name: str | None,
    phone: str | None,
    lines: list[OrderItemCreate],
    enforce_hours: bool = True,
) -> Order:
    """建立訂單（線上和櫃台共用）：檢查營業狀態、菜單、算總價、給取餐號碼、記下當下的預估。
    線上訂單的姓名和手機要在呼叫前先驗證過；櫃台兩者都可以是 None。

    營業規則（409 Conflict：請求本身沒錯，但目前的狀態不允許）：
      - 店家按了「暫停接單」→ 線上、櫃台都不能下單。
      - 不在營業時間內 → 學生線上訂單和「非店家本人」的櫃台訂單不能下單；
        店家自己的櫃台點餐（enforce_hours=False）不受營業時間限制，因為人已經在店裡服務客人了。
      - 線上訂單的預計完成時間如果晚於這一段的打烊時間，也擋下來（取餐前店就關了）。"""
    now = utc_now()
    hours = hours_status(store.opening_hours, now)
    check_store_accepting(store, now, hours, check_hours=enforce_hours)

    date = business_date(now)
    order = Order(
        store_id=store.id,
        source=source,
        business_date=date,
        pickup_number=next_pickup_number(session, store.id, date),
        customer_name=customer_name,
        phone=phone,
        created_at=now,
        updated_at=now,
    )
    total = 0
    for line in lines:
        menu_item = session.get(MenuItem, line.menu_item_id)
        # 確認這道菜存在、而且真的是這家店的菜（不能在 A 店點 B 店的菜）
        if menu_item is None or menu_item.store_id != store.id:
            raise HTTPException(status_code=400, detail=f"餐點 {line.menu_item_id} 不屬於這家店")
        if not menu_item.is_available:
            raise HTTPException(status_code=409, detail=f"「{menu_item.name}」已經賣完了")
        order.items.append(
            OrderItem(menu_item_id=menu_item.id, name=menu_item.name, unit_price=menu_item.price, quantity=line.quantity)
        )
        total += menu_item.price * line.quantity
    order.total_price = total

    session.add(order)
    session.flush()  # 先拿到 order.id，才能算前面有幾張單
    _, wait, _ = estimate_for_order(session, order, store)
    ready_at = now + timedelta(minutes=wait)
    if enforce_hours and hours.closes_at is not None and ready_at > hours.closes_at:
        # 預計做好的時候店已經打烊 → 不收單（不留下這張訂單）
        session.rollback()
        ready_zh = ready_at.astimezone(BUSINESS_TZ).strftime("%H:%M")
        close_zh = hours.closes_at.astimezone(BUSINESS_TZ).strftime("%H:%M")
        raise closed_error(
            "pickup_after_close",
            f"「{store.name}」預計 {ready_zh} 才做得好，但 {close_zh} 就打烊了，來不及取餐，請改天再訂。",
            f"{store.name} would only finish your order around {ready_zh}, but it closes at {close_zh}, so we can't take it. Please try another time.",
            store,
            closes_at=hours.closes_at.isoformat(),
            estimated_ready_at=ready_at.isoformat(),
        )
    order.initial_wait_minutes = wait
    order.initial_estimated_ready_at = ready_at
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def mark_picked_up(session: Session, order: Order) -> Order:
    """把「可取餐」的訂單標成已取餐。學生和店家都可以按，誰先按都算數；有留手機就加點。"""
    if OrderStatus(order.status) == OrderStatus.picked_up:
        raise HTTPException(status_code=409, detail="這張訂單已經取餐了")
    if OrderStatus(order.status) != OrderStatus.ready:
        raise HTTPException(status_code=409, detail="餐點做好之後才能取餐")
    return advance_order(session, order, OrderStatus.picked_up)


def advance_order(session: Session, order: Order, new_status: OrderStatus) -> Order:
    """訂單往下一步：記下時間點；取餐完成時，有留手機就自動加點（學生或店家按都可以）。"""
    current = OrderStatus(order.status)
    expected = NEXT_STATUS.get(current)
    if new_status != expected:
        raise HTTPException(
            status_code=409,
            detail=f"訂單目前是 {current.value}，下一步只能是 {expected.value if expected else '（已完成）'}",
        )
    now = utc_now()
    order.status = new_status
    order.updated_at = now
    if new_status == OrderStatus.preparing:
        order.started_at = now
    elif new_status == OrderStatus.ready:
        order.ready_at = now
        if order.started_at is None:
            order.started_at = now
    elif new_status == OrderStatus.picked_up:
        order.picked_up_at = now
        if order.phone:
            session.add(
                PointEntry(phone=order.phone, delta=config.POINTS_PER_ORDER, reason="order_completed", order_id=order.id)
            )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def points_balance(session: Session, phone: str) -> int:
    """點數餘額 = 帳本裡這個手機號碼所有 delta 的加總。"""
    statement = select(func.coalesce(func.sum(PointEntry.delta), 0)).where(PointEntry.phone == phone)
    return session.exec(statement).one()
