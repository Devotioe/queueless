"""
seed_leaderboard.py —— 首頁「本週人氣榜」的示範訂單。

種子資料裡只有大隻佬食堂有歷史訂單，其他店家只有今天幾張示範單，所以本週榜單幾乎都是大隻佬的品項，
飲料也只有個位數。這裡替「本週」（週一 12:00 台灣時間 ～ 現在）補上各店已取餐的示範訂單，讓頒獎台有變化。

- 固定亂數種子（同一週、同一天跑結果一樣），不會用到課堂 demo 學生 0912345678。
- 取餐號碼從每家店當天現有的最大號碼往後排，不會跟現有訂單衝突。
- 時間只放在「已經過去」的時段；今天的單放在現有示範單之前，不會影響現在的號碼佇列（都是已取餐）。
- 只在「本週還沒有榜單示範訂單」時才補（customer_name 以 MARKER 開頭），所以 --keep-data 重跑、
  或跨週後第一次啟動，都會自動補上當週的資料，不會重複。
"""

import random
from datetime import date, datetime, timedelta, timezone

from sqlmodel import Session, select

from app import clock
from app.leaderboard import week_window
from app.models import MenuItem, Order, OrderItem, OrderSource, OrderStatus, Store
from app.services import BUSINESS_TZ, as_utc

MARKER = "榜單示範"  # 訂單 customer_name 的前綴，用來判斷本週是否已經補過

# 目標：本週每個品項大約被點幾份（含原本的種子訂單；不夠才補）。沒列到的品項補少量。
# 只寫品項名稱，用 (店名, 品項名) 找菜單。
TARGETS: dict[tuple[str, str], int] = {
    # 食物
    ("喜記港式燒臘", "叉燒飯"): 104,
    ("楽坡", "楽坡雞腿弁當"): 96,
    ("大隻佬食堂", "牛肉麵"): 0,  # 原本就很多，不另外補
    ("雞肉本家 政大店", "好吃雞肉飯"): 72,
    ("永康街左撇子", "滷肉飯"): 66,
    ("麥當勞", "大麥克"): 61,
    ("原丼力", "燒肉牛丼飯"): 52,
    ("給力盒子-政大店", "南加州烤雞腿餐盒"): 47,
    ("徐師傅海鮮什錦麵", "海鮮什錦麵"): 44,
    ("展弟拉麵店", "蒜香拉麵"): 40,
    ("阿里郎韓國小吃", "烤肉蓋飯"): 37,
    ("允浩自助餐", "雞腿便當"): 33,
    ("鬼匠拉麵", "鬼匠豚骨拉麵套餐"): 30,
    ("尚欣早午餐·宵夜", "起司蛋餅"): 26,
    ("素還真", "脆皮素魚排便當"): 22,
    ("Come See Pizza", "瑪格麗特披薩"): 8,
    ("八方雲集 政大店", "招牌鍋貼（10 顆）"): 8,
    ("米樂", "招牌飯糰"): 7,
    ("小確幸", "雞肉丼"): 6,
    # 飲料
    ("50嵐", "珍珠奶茶"): 52,
    ("龍角", "蜜緗珍奶"): 45,
    ("得正#台北政大計劃", "春烏龍"): 38,
    ("50嵐", "四季春青茶"): 30,
    ("龍角", "龍涎鮮奶茶"): 26,
    ("小廢墟咖啡館", "拿鐵"): 21,
    ("得正#台北政大計劃", "珍珠奶茶"): 18,
    ("50嵐", "檸檬綠"): 14,
    ("龍角", "冬瓜雷夢"): 12,
    ("小廢墟咖啡館", "美式咖啡"): 9,
    ("米樂", "烏龍茶"): 6,
    ("得正#台北政大計劃", "焙烏龍鮮奶"): 5,
}

LUNCH_HOURS = [11, 12, 12, 12, 13, 13]
DINNER_HOURS = [17, 18, 18, 19]


def _naive_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc)


def ensure_week_orders(engine, now: datetime | None = None) -> int:
    """本週還沒有榜單示範訂單就補上。回傳新增的訂單數。"""
    from seed import DEMO_STUDENT_PHONE, SAMPLE_CUSTOMERS

    now = now or clock.now()
    start, _ = week_window(now)
    start_utc = start.astimezone(timezone.utc)
    added = 0
    with Session(engine) as session:
        stores = session.exec(select(Store)).all()
        if not stores:
            return 0
        existing = session.exec(select(Order).where(Order.customer_name.startswith(MARKER))).all()  # type: ignore[union-attr]
        for o in existing:
            created = as_utc(o.created_at)
            if created is not None and created >= start_utc:
                return 0  # 本週已經補過

        rng = random.Random(f"leaderboard-{start.date().isoformat()}")
        menus: dict[int, list[MenuItem]] = {}
        for s in stores:
            menus[s.id] = session.exec(select(MenuItem).where(MenuItem.store_id == s.id)).all()
        by_name = {s.name: s for s in stores}

        # 本週目前每個 (店, 品項) 的份數
        current: dict[tuple[int, str], int] = {}
        rows = session.exec(
            select(Order, OrderItem).join(OrderItem, OrderItem.order_id == Order.id)
            .where(Order.status.in_((OrderStatus.ready, OrderStatus.picked_up)))  # type: ignore[attr-defined]
        ).all()
        for o, it in rows:
            created = as_utc(o.created_at)
            if created is not None and created >= start_utc:
                key = (o.store_id, it.name)
                current[key] = current.get(key, 0) + it.quantity

        # 可以放訂單的日子：本週開始那天到今天（台灣時間）
        today = now.astimezone(BUSINESS_TZ).date()
        days: list[date] = []
        d = start.date()
        while d <= today:
            days.append(d)
            d += timedelta(days=1)

        # 每家店每天已用掉的最大號碼
        next_no: dict[tuple[int, str], int] = {}

        def take_number(store_id: int, day: date) -> int:
            key = (store_id, day.isoformat())
            if key not in next_no:
                mx = session.exec(
                    select(Order.pickup_number).where(Order.store_id == store_id, Order.business_date == day.isoformat())
                ).all()
                next_no[key] = max(mx, default=0) + 1
            n = next_no[key]
            next_no[key] += 1
            return n

        def slots() -> list[datetime]:
            out = []
            for day in days:
                for h in LUNCH_HOURS + (DINNER_HOURS if day.weekday() >= 5 else []):
                    t = datetime(day.year, day.month, day.day, h, rng.randrange(60), tzinfo=BUSINESS_TZ)
                    if start <= t <= now.astimezone(BUSINESS_TZ) - timedelta(minutes=30):
                        out.append(t)
            return out

        plan: list[tuple[Store, MenuItem, int]] = []
        for s in stores:
            if s.is_hidden:
                continue
            for m in menus[s.id]:
                target = TARGETS.get((s.name, m.name))
                if target is None:
                    # 沒列到的品項：補到 2～5 份，讓 Top 10 以外也有東西
                    target = 2 + (sum(map(ord, s.name + m.name)) % 4)
                missing = target - current.get((s.id, m.name), 0)
                if missing > 0:
                    plan.append((s, m, missing))

        customers = [c for c in SAMPLE_CUSTOMERS if c[1] != DEMO_STUDENT_PHONE]
        for s, m, missing in plan:
            left = missing
            while left > 0:
                qty = 2 if left >= 2 and rng.random() < 0.18 else 1
                qty = min(qty, left)
                left -= qty
                options = slots()
                if not options:
                    break
                t = rng.choice(options)
                name, phone = customers[rng.randrange(len(customers))]
                created = t.astimezone(timezone.utc)
                prep = m.default_prep_minutes or s.avg_prep_minutes
                order = Order(
                    store_id=s.id, source=OrderSource.counter if rng.random() < 0.25 else OrderSource.online,
                    business_date=t.date().isoformat(), pickup_number=take_number(s.id, t.date()),
                    customer_name=f"{MARKER}・{name}", phone=phone, status=OrderStatus.picked_up,
                    total_price=m.price * qty, created_at=_naive_utc(created),
                    initial_wait_minutes=prep * qty,
                    initial_estimated_ready_at=_naive_utc(created + timedelta(minutes=prep * qty)),
                )
                order.started_at = _naive_utc(created + timedelta(minutes=1))
                order.ready_at = _naive_utc(created + timedelta(minutes=1 + prep * qty))
                order.picked_up_at = _naive_utc(created + timedelta(minutes=3 + prep * qty))
                order.updated_at = order.picked_up_at
                order.items = [OrderItem(menu_item_id=m.id, name=m.name, unit_price=m.price, quantity=qty)]
                session.add(order)
                added += 1
        session.commit()
    if added:
        print(f"已補上本週人氣榜的示範訂單 {added} 張")
    return added
