"""
seed.py —— 放一些範例資料（店家、菜單、訂單、取餐後回饋）到資料庫，方便開發測試。

執行方式（在 backend/ 資料夾裡、啟用 venv 之後）：
    python seed.py
⚠️ 會先「清空」所有資料再重新建立，不要在正式環境跑！
（座標是政大校園附近的大概位置，之後做地圖再校正。）

【店名】以下店名與位置對應政大校內／指南路一帶真實商家，方便課堂 demo 辨識。
菜單品項盡量依公開菜單或官方資料；部分價格找不到現場最新價，會在註解標「示範價」。
訂單、回饋、等待人數都是 demo 虛構資料，不是真實排隊狀況。

【新設計】等待時間 = 還沒做好的訂單數（線上 + 櫃台）× 每單分鐘，所以範例資料直接放訂單：
  🟢 綠：學姊廚房（0 張，不用等）、牽牽手早午餐、得正#台北政大計劃、大隻佬食堂、
        八哥重慶酸辣粉 政大店、給力盒子-政大店、雞肉本家 政大店
  🟡 黃：允浩自助餐、八方雲集 政大店、政大原汁牛肉麵
  🔴 紅：阿關麵店、石鍋軒 政大店
  ⏸ 休息中：胖子炸雞（示範「暫停接單」）
每家店也有幾張今天稍早已取餐的訂單（讓號碼從 1 開始往上排、也提供「實際製作時間」），
部分店家附上取餐後回饋（比預估早 / 晚幾分鐘），店家端會看到準確度統計。
這些佇列訂單會掛在虛構的其他顧客名下；課堂 demo 學生「陳小美 / 0912345678」
不會有任何種子訂單或點數，重新 seed 後學生端是空的，點數從 0 開始。
大隻佬食堂的歷史報表訂單不留姓名和手機（匿名）。

【報表 demo】各品項都有「示範成本」（約售價的 38–50%）；大隻佬食堂的「紅油抄手」故意不設成本，
用來示範「未設定成本」的提示。大隻佬食堂另外有從去年 1 月到昨天的歷史已取餐訂單（亂數但固定種子），
今天也有稍早時段的訂單，所以「今天 / 本月 / 本年」報表一開始就有資料（只有重新 seed 才會產生）。

課堂 demo 預設店家是 id=6「大隻佬食堂」：
  http://localhost:5174/?store=6#board  與  #calling
"""

import random
from datetime import date, datetime, timedelta

from sqlmodel import Session, SQLModel

from app.database import create_db_and_tables, engine
from app import config
from app.models import (
    MenuItem, Order, OrderFeedback, OrderItem, OrderSource, OrderStatus, PointEntry, Store, utc_now,
)
from app.services import BUSINESS_TZ, business_date

# 店名、位置為政大周邊真實商家；菜單盡量依公開資料，標「示範價」者僅供 demo。
# queue = (今天已取餐, 可取餐, 製作中, 已下單, [取餐後回饋：早(-)/晚(+)幾分鐘])
SAMPLE_STORES = [
    {
        "name": "允浩自助餐", "category": "便當", "tags": "自助餐,便宜,大碗",
        "building": "安九食堂 A 區", "latitude": 24.97977, "longitude": 121.57154,
        "description": "自強九舍安九食堂 A 區，自助餐（Dish Bar）", "avg_prep_minutes": 2,
        # 自助餐多為現場夾菜；下列為示範用的常見品項與價格
        "menu": [("自助餐一份", 90), ("雞腿便當", 110), ("排骨便當", 105), ("白飯加大", 10)],
        "queue": (5, 1, 2, 4, []),  # 6 張還沒做好 × 2 分 = 12 分 → 🟡
    },
    {
        "name": "阿關麵店", "category": "麵", "tags": "麵食,小菜",
        "building": "集英樓 1 樓", "latitude": 24.98731, "longitude": 121.57440,
        "description": "集英樓 1 樓麵店（Noodle Dishes）", "avg_prep_minutes": 4,
        # 未找到完整公開價目，品項與價格為示範
        "menu": [("牛肉麵", 130), ("麻醬乾麵", 60), ("餛飩湯麵", 70), ("燙青菜", 35)],
        "queue": (6, 2, 2, 5, [3, 2, 4, 2]),  # 7 張 × 4 分 = 28 分 → 🔴
    },
    {
        "name": "學姊廚房", "category": "簡餐", "tags": "簡餐,融合料理",
        "building": "藝文中心 4 樓", "latitude": 24.98178, "longitude": 121.57231,
        "description": "藝文中心 4 樓（Vixay & Partners’ Fusion Kitchen）", "avg_prep_minutes": 3,
        # 校訊曾介紹打拋豬、風味雞塊等套餐；價格為示範
        "menu": [("打拋豬飯", 140), ("風味雞塊餐", 130), ("蔬食簡餐", 120)],
        "queue": (1, 0, 0, 0, []),  # 0 張 → 不用等 🟢
    },
    {
        "name": "牽牽手早午餐", "category": "早午餐", "tags": "早午餐,蛋餅,漢堡",
        "building": "安九食堂 F 區", "latitude": 24.97977, "longitude": 121.57154,
        "description": "自強九舍安九食堂 F 區（Meal & Baking）", "avg_prep_minutes": 3,
        # 未找到完整公開價目，品項與價格為示範
        "menu": [("起司豬排堡", 70), ("鮪魚蛋餅", 45), ("火腿蛋吐司", 50)],
        "queue": (4, 1, 1, 0, []),  # 1 張 × 3 分 = 3 分 → 🟢
    },
    {
        "name": "得正#台北政大計劃", "category": "飲料", "tags": "手搖,茶飲,烏龍",
        "building": "指南路二段65號1樓", "latitude": 24.98650, "longitude": 121.57540,
        "description": "得正 OOLONG TEA PROJECT 台北政大計劃", "avg_prep_minutes": 2,
        # 2026 公開菜單中杯價
        "menu": [("珍珠奶茶", 50), ("春烏龍", 30), ("焙烏龍鮮奶", 50), ("檸檬春烏龍", 45)],
        "queue": (4, 0, 1, 1, []),  # 2 張 × 2 分 = 4 分 → 🟢
    },
    {
        # demo 預設店家（id=6）：?store=6#board / #calling
        "name": "大隻佬食堂", "category": "麵", "tags": "牛肉麵,麵食,便當",
        "building": "指南路二段46號", "latitude": 24.98769, "longitude": 121.57520,
        "description": "牛肉麵、蔥燒雞腿麵、紅燒牛肉飯", "avg_prep_minutes": 2,
        # 品項來自 Uber Eats 菜單；牛肉麵 130 元見公開整理，其餘為示範價
        "menu": [("牛肉麵", 130), ("半筋半肉牛肉麵", 150), ("蔥燒雞腿乾麵", 130), ("紅燒牛肉飯", 140), ("紅油抄手", 70)],
        "queue": (5, 1, 1, 3, [0, -1, 0, 1]),  # 4 張 × 2 分 = 8 分 → 🟢；回饋顯示預估很準（demo 時多 1 張就會變黃）
    },
    {
        "name": "石鍋軒 政大店", "category": "韓式", "tags": "石鍋拌飯,韓式",
        "building": "指南路二段42號", "latitude": 24.98764, "longitude": 121.57514,
        "description": "石鍋拌飯、辣炒雞、韓式鍋物", "avg_prep_minutes": 5,
        # 未找到完整公開價目，品項依店型，價格為示範
        "menu": [("石鍋拌飯", 140), ("辣炒雞肉飯", 125), ("泡菜豆腐鍋", 130), ("韓式炸雞（半份）", 120)],
        "queue": (4, 1, 2, 3, []),  # 5 張 × 5 分 = 25 分 → 🔴
    },
    {
        "name": "八方雲集 政大店", "category": "水餃", "tags": "水餃,鍋貼,酸辣湯",
        "building": "指南路二段47號", "latitude": 24.98803, "longitude": 121.57445,
        "description": "八方雲集鍋貼水餃專賣店 政大店", "avg_prep_minutes": 3,
        # 2026 北部菜單：鍋貼／水餃 7 元（10 顆 70）、酸辣湯餃 90、酸辣湯 35
        "menu": [("招牌鍋貼（10 顆）", 70), ("招牌水餃（10 顆）", 70), ("韭菜水餃（10 顆）", 70), ("酸辣湯餃", 90), ("酸辣湯", 35)],
        "queue": (4, 1, 1, 3, [-2, -3, -2]),  # 4 張 × 3 分 = 12 分 → 🟡
    },
    {
        # ⏸ 休息中：示範「暫停接單」的店家（is_open=False），學生端會顯示休息中
        "name": "胖子炸雞", "category": "炸物", "tags": "炸雞,宵夜",
        "building": "安九食堂 D 區", "latitude": 24.97974, "longitude": 121.57154,
        "description": "自強九舍安九食堂 D 區（Fried Chicken）；實際多為下午／晚上營業，demo 設為休息中",
        "avg_prep_minutes": 4, "is_open": False,
        # 未找到完整公開價目，品項與價格為示範
        "menu": [("炸雞（一份）", 90), ("雞排", 80), ("雞翅（2 支）", 50)],
        "queue": (0, 0, 0, 0, []),
    },
    {
        "name": "政大原汁牛肉麵", "category": "麵", "tags": "牛肉麵,原汁",
        "building": "指南路二段59號1樓", "latitude": 24.98755, "longitude": 121.57490,
        "description": "登記商號：知芯小吃店", "avg_prep_minutes": 4,
        # 未找到公開菜單，品項與價格為示範
        "menu": [("原汁牛肉麵", 150), ("清燉牛肉麵", 150), ("牛肉湯", 90), ("滷蛋", 15), ("燙青菜", 35)],
        "queue": (4, 1, 1, 2, [2, 1, 2]),  # 4 張 × 4 分 = 16 分 → 🟡
    },
    {
        "name": "八哥重慶酸辣粉 政大店", "category": "小吃", "tags": "酸辣粉,重慶,辣",
        "building": "指南路二段89號", "latitude": 24.98785, "longitude": 121.57528,
        "description": "重慶酸辣粉、酸辣拉麵（商號巴滔小吃店）", "avg_prep_minutes": 3,
        # 舊址菜單結構（配料＋紅薯粉／拉麵，可調酸辣）；價格為示範
        "menu": [("牛肉綜合酸辣粉", 110), ("豬肉綜合酸辣粉", 100), ("肥腸酸辣粉", 115), ("紅油抄手", 70)],
        "queue": (3, 0, 1, 1, []),  # 2 張 × 3 分 = 6 分 → 🟢
    },
    {
        "name": "給力盒子-政大店", "category": "便當", "tags": "健康餐盒,便當",
        "building": "集英樓 1 樓", "latitude": 24.98731, "longitude": 121.57440,
        "description": "Get Power Healthy Boxed Meal，集英樓 1 樓", "avg_prep_minutes": 3,
        # 品項參考連鎖店公開餐盒名稱；政大店現場價未確認，下列為示範價
        "menu": [("南加州烤雞腿餐盒", 160), ("義式烤雞腿餐盒", 160), ("舒肥雞胸餐盒", 150), ("蔬食餐盒", 140)],
        "queue": (3, 1, 1, 1, []),  # 3 張 × 3 分 = 9 分 → 🟢
    },
    {
        "name": "雞肉本家 政大店", "category": "便當", "tags": "雞肉飯,獅子頭,便當",
        "building": "指南路二段81號", "latitude": 24.98788, "longitude": 121.57516,
        "description": "雞肉飯專賣（政大店）", "avg_prep_minutes": 3,
        # 政大店 Dcard／分店食記：好吃雞肉飯約 120；其餘為示範價
        "menu": [("好吃雞肉飯", 120), ("紅燒獅子頭飯", 120), ("獅子頭雞肉飯", 150), ("雙份雞肉飯", 180)],
        "queue": (4, 1, 0, 2, [0, -1, 0]),  # 3 張 × 3 分 = 9 分 → 🟢
    },
]


# 課堂 demo 學生（DEMO.md 預備顧客）。種子資料不可使用這個身分，
# 否則學生一端開 app、一填這個手機就會看到別人的等候／歷史訂單。
DEMO_STUDENT_NAME = "陳小美"
DEMO_STUDENT_PHONE = "0912345678"

# 範例顧客的姓名與手機（虛構），輪流掛在店家佇列訂單上。不含上面的 demo 學生。
SAMPLE_CUSTOMERS = [
    ("林志偉", "0922333444"),
    ("黃雅婷", "0933123456"),
    ("張家豪", "0955678901"),
    ("吳佩珊", "0966789012"),
    ("劉冠宇", "0977890123"),
    ("蔡佳玲", "0988901234"),
    ("周建宏", "0911002233"),
    ("許雅芳", "0922113344"),
    ("鄭冠廷", "0933224455"),
    ("謝怡君", "0955335566"),
    ("馮俊傑", "0966446677"),
    ("蘇欣怡", "0977557788"),
    ("葉宗翰", "0988668899"),
    ("羅佳慧", "0911778899"),
    ("高子軒", "0922889900"),
    ("江筱琪", "0933990011"),
    ("馬志成", "0955001122"),
    ("韓雨婷", "0966112233"),
    ("曾柏翰", "0977223344"),
]


def build_orders(store: Store, queue: tuple, now, number_offset: int = 0) -> tuple[list[Order], list[OrderFeedback]]:
    """依 queue 設定產生今天的訂單：號碼從 1 開始，線上 / 櫃台交錯，時間由早到晚。"""
    done, ready, preparing, pending, feedback = queue
    prep = store.avg_prep_minutes
    menu = store.menu_items
    statuses = (
        [OrderStatus.picked_up] * done + [OrderStatus.ready] * ready
        + [OrderStatus.preparing] * preparing + [OrderStatus.pending] * pending
    )
    total = len(statuses)
    orders: list[Order] = []
    for idx, status in enumerate(statuses):
        number = idx + 1 + number_offset
        # 每 3 張有 1 張是櫃台點的；櫃台客人一半不留姓名和手機（現場沒報）
        source = OrderSource.counter if number % 3 == 0 else OrderSource.online
        name, phone = SAMPLE_CUSTOMERS[(store.id * 3 + idx) % len(SAMPLE_CUSTOMERS)]
        if source == OrderSource.counter and number % 2 == 1:
            name, phone = None, None
        created = now - timedelta(minutes=(total - idx) * 3 + 1)  # 越前面的號碼越早下單
        item = menu[idx % len(menu)]
        qty = 2 if idx % 4 == 3 else 1
        order = Order(
            store_id=store.id, source=source, business_date=business_date(now), pickup_number=number,
            customer_name=name, phone=phone, status=status, total_price=item.price * qty,
            created_at=created, updated_at=created,
            initial_wait_minutes=prep * 2, initial_estimated_ready_at=created + timedelta(minutes=prep * 2),
        )
        order.items = [OrderItem(menu_item_id=item.id, name=item.name, unit_price=item.price, quantity=qty)]
        if status in (OrderStatus.preparing, OrderStatus.ready, OrderStatus.picked_up):
            order.started_at = created + timedelta(minutes=1)
        if status in (OrderStatus.ready, OrderStatus.picked_up):
            # 實際製作時間 ≈ 每單分鐘（稍微上下浮動），提供「最近實際製作時間」的資料。
            # 大隻佬食堂的歷史訂單依品項有不同的製餐時間，今天的訂單也照同樣的品項時間，平均才一致
            if store.name == HISTORY_STORE_NAME:
                actual = max(1.0, actual_prep(store, item.name) + (0, 0.5, -0.5, 0)[idx % 4])
            else:
                actual = max(1, prep + (0, 1, -1, 0)[idx % 4])
            order.ready_at = order.started_at + timedelta(minutes=actual)
        if status == OrderStatus.picked_up:
            order.picked_up_at = order.ready_at + timedelta(minutes=1)
        if status == OrderStatus.preparing:
            order.started_at = now - timedelta(minutes=1)  # 剛開始做
        order.updated_at = order.picked_up_at or order.ready_at or order.started_at or created
        orders.append(order)
    feedbacks = [
        OrderFeedback(order_id=0, store_id=store.id, delta_minutes=d, created_at=now - timedelta(minutes=20 - k))
        for k, d in enumerate(feedback)
    ]
    return orders, feedbacks


# ---------------------------------------------------------------------------
# 報表用的歷史訂單（只給大隻佬食堂）：亂數但固定種子，每次 seed 結果一樣
# ---------------------------------------------------------------------------
HISTORY_STORE_NAME = "大隻佬食堂"
ITEM_WEIGHTS = [38, 17, 20, 15, 10]  # 對應菜單順序：牛肉麵 / 半筋半肉 / 蔥燒雞腿乾麵 / 紅燒牛肉飯 / 紅油抄手
HOUR_WEIGHTS = {8: 1, 9: 3, 10: 4, 11: 10, 12: 22, 13: 14, 14: 3, 15: 2, 16: 3, 17: 7, 18: 9, 19: 3, 20: 1}


def _local_to_utc(d: date, hour: int, minute: int) -> datetime:
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=BUSINESS_TZ).astimezone(utc_now().tzinfo)


def _history_order(store: Store, rng: random.Random, d: date, hour: int, number: int) -> Order:
    """一張已取餐的歷史訂單：1~3 種品項，偶爾買 2 份。"""
    menu = store.menu_items
    lines = rng.choices(range(len(menu)), weights=ITEM_WEIGHTS[: len(menu)], k=rng.choices([1, 2, 3], [60, 30, 10])[0])
    picked = sorted(set(lines))
    created = _local_to_utc(d, hour, rng.randrange(0, 60))
    order = Order(
        store_id=store.id, source=OrderSource.counter if rng.random() < 0.3 else OrderSource.online,
        business_date=d.isoformat(), pickup_number=number, status=OrderStatus.picked_up,
        created_at=created,
        initial_wait_minutes=store.avg_prep_minutes * 2,
        initial_estimated_ready_at=created + timedelta(minutes=store.avg_prep_minutes * 2),
    )
    order.items = []
    for i in picked:
        qty = 2 if rng.random() < 0.15 else 1
        order.items.append(OrderItem(menu_item_id=menu[i].id, name=menu[i].name, unit_price=menu[i].price, quantity=qty))
    order.total_price = sum(it.unit_price * it.quantity for it in order.items)
    # 時間點：下單 →（約 1 分）接單開始製作 →（這一單的製餐時間）做好 →（客人來拿，0~4 分）取餐
    # 製餐時間依品項：取訂單裡「最慢的品項」的示範製餐時間，再乘上隨機浮動（見 ITEM_PREP）
    base = max(actual_prep(store, it.name) for it in order.items)
    prep = max(1.0, base * rng.uniform(0.75, 1.25))
    order.started_at = created + timedelta(minutes=rng.uniform(0.5, 1.5))
    order.ready_at = order.started_at + timedelta(minutes=prep)
    order.picked_up_at = order.ready_at + timedelta(minutes=rng.uniform(0.5, 4))
    order.updated_at = order.picked_up_at
    return order


def build_history(store: Store, now) -> tuple[list[Order], int]:
    """回傳 (歷史訂單, 今天稍早已經用掉的取餐號碼數)。去年 1 月 1 日到昨天 + 今天稍早的時段。"""
    rng = random.Random(20261207)
    today = date.fromisoformat(business_date(now))
    d = date(today.year - 1, 1, 1)
    orders: list[Order] = []
    hours = list(HOUR_WEIGHTS)
    weights = list(HOUR_WEIGHTS.values())
    while d < today:
        if d.weekday() >= 5:
            n = rng.choice([0, 0, 2, 4])  # 週末學生少
        else:
            base = 30
            if d.month in (7, 8):
                base = 8  # 暑假
            elif d.month in (1, 2) and (d.month == 2 or d.day > 15):
                base = 12  # 寒假
            n = max(0, int(rng.gauss(base, base * 0.18)))
        hrs = sorted(rng.choices(hours, weights=weights, k=n))
        for number, h in enumerate(hrs, start=1):
            orders.append(_history_order(store, rng, d, h, number))
        d += timedelta(days=1)

    # 今天稍早（8 點到現在的前一個小時）：讓「今天」的小時圖不是只有最後幾分鐘
    local_now = now.astimezone(BUSINESS_TZ)
    earlier_hours = sorted(rng.choices(
        [h for h in hours if h < local_now.hour], weights=[HOUR_WEIGHTS[h] for h in hours if h < local_now.hour], k=18,
    )) if local_now.hour > 8 else []
    for number, h in enumerate(earlier_hours, start=1):
        orders.append(_history_order(store, rng, today, h, number))
    return orders, len(earlier_hours)


# 品項製餐時間（示範）：(店家, 品項) → (預設製餐時間（分鐘）, 歷史訂單的實際平均製餐時間（分鐘）)
# 預設值等於店家的「每單分鐘」，所以一開始的等待時間和紅綠燈跟以前一樣；
# 實際平均故意和預設有點差距，店家可以在「品項設定」按「套用平均」改用實際值。
# 製餐時間 = 接單開始製作 → 做好了。沒列到的品項：預設 = 店家每單分鐘。
ITEM_PREP: dict[tuple[str, str], tuple[int, float]] = {
    # 大隻佬食堂（每單 2 分）
    ("大隻佬食堂", "牛肉麵"): (2, 4.0),
    ("大隻佬食堂", "半筋半肉牛肉麵"): (2, 4.5),
    ("大隻佬食堂", "蔥燒雞腿乾麵"): (2, 3.5),
    ("大隻佬食堂", "紅燒牛肉飯"): (2, 3.0),
    ("大隻佬食堂", "紅油抄手"): (2, 2.5),
    # 其他店家：預設沿用店家每單分鐘
}


def demo_prep(store: Store, item_name: str) -> int:
    return ITEM_PREP.get((store.name, item_name), (store.avg_prep_minutes, 0))[0]


def actual_prep(store: Store, item_name: str) -> float:
    """歷史訂單裡這個品項的示範實際製餐時間（沒列到 = 店家每單分鐘）。"""
    return ITEM_PREP.get((store.name, item_name), (0, store.avg_prep_minutes))[1]


# 示範成本：大約售價的 38–50%。大隻佬食堂用手動指定的值，其中「紅油抄手」故意不設
STORE6_COSTS = {"牛肉麵": 58, "半筋半肉牛肉麵": 72, "蔥燒雞腿乾麵": 52, "紅燒牛肉飯": 60, "紅油抄手": None}


def demo_cost(store_name: str, item_name: str, price: int) -> int | None:
    if store_name == HISTORY_STORE_NAME:
        return STORE6_COSTS.get(item_name)
    ratio = 0.38 + (sum(map(ord, store_name + item_name)) % 13) / 100  # 0.38 ~ 0.50，固定不隨機
    return round(price * ratio)


def seed() -> None:
    from app import models  # noqa: F401  （確保資料表定義已載入）

    # 刪掉所有資料表再重建 = 清空資料庫（也把舊版的回報資料表一起清掉）
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS queuereport")
    SQLModel.metadata.drop_all(engine)
    create_db_and_tables()

    now = utc_now()
    order_count = 0
    with Session(engine) as session:
        for sample in SAMPLE_STORES:
            data = dict(sample)  # 複製一份再 pop，才不會改到原本的範例資料
            menu = data.pop("menu")
            queue = data.pop("queue")
            store = Store(**data)  # ** 把字典展開成關鍵字參數：Store(name=..., category=..., ...)
            # 透過 Relationship 直接把菜單掛在店家底下，commit 時會一起存進去
            store.menu_items = [
                MenuItem(name=n, price=p, unit_cost=demo_cost(store.name, n, p), default_prep_minutes=demo_prep(store, n))
                for n, p in menu
            ]
            session.add(store)
            session.flush()  # 先拿到 store.id 和菜單 id，下面的訂單要用

            history: list[Order] = []
            used_numbers = 0
            if store.name == HISTORY_STORE_NAME:
                history, used_numbers = build_history(store, now)
            orders, feedbacks = build_orders(store, queue, now, number_offset=used_numbers)
            session.add_all(history)
            session.add_all(orders)
            session.flush()
            # 回饋掛在「已取餐」的訂單上，並給點數（跟真的回饋一樣）
            done_orders = [o for o in orders if o.status == OrderStatus.picked_up]
            for order in done_orders:
                if order.phone:
                    session.add(PointEntry(phone=order.phone, delta=config.POINTS_PER_ORDER,
                                           reason="order_completed", order_id=order.id, created_at=order.picked_up_at))
            for fb, order in zip(feedbacks, reversed(done_orders)):
                fb.order_id = order.id
                if order.phone:
                    fb.points_awarded = config.POINTS_PER_FEEDBACK
                    session.add(PointEntry(phone=order.phone, delta=config.POINTS_PER_FEEDBACK,
                                           reason="eta_feedback", order_id=order.id, created_at=fb.created_at))
                session.add(fb)
            order_count += len(orders) + len(history)
        session.commit()

        # 再確認一次：demo 學生身上不能留下種子訂單或點數
        from sqlmodel import select
        leftover_orders = session.exec(select(Order).where(Order.phone == DEMO_STUDENT_PHONE)).all()
        leftover_points = session.exec(select(PointEntry).where(PointEntry.phone == DEMO_STUDENT_PHONE)).all()
        if leftover_orders or leftover_points:
            raise RuntimeError(
                f"種子資料不可掛在 {DEMO_STUDENT_NAME} / {DEMO_STUDENT_PHONE} 名下"
                f"（訂單 {len(leftover_orders)}、點數 {len(leftover_points)}）"
            )
    print(f"已建立 {len(SAMPLE_STORES)} 家範例店家、{order_count} 張範例訂單 ✅")
    print(f"課堂 demo 學生（{DEMO_STUDENT_NAME} / {DEMO_STUDENT_PHONE}）沒有種子訂單，點數從 0 開始")


if __name__ == "__main__":
    seed()
