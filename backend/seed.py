"""
seed.py —— 放一些範例資料（店家、菜單、訂單、取餐後回饋）到資料庫，方便開發測試。

執行方式（在 backend/ 資料夾裡、啟用 venv 之後）：
    python seed.py
⚠️ 會先「清空」所有資料再重新建立，不要在正式環境跑！
（座標是政大校園附近的大概位置，只是範例，之後做地圖再校正。）

【重要】這裡所有店家、菜單、價格、訂單、回饋都是「範例資料（SAMPLE DATA）」，
店名是為了 demo 虛構的，並不代表政大周邊真實的商家，也不是真實的排隊數據。

【新設計】等待時間 = 還沒做好的訂單數（線上 + 櫃台）× 每單分鐘，所以範例資料直接放訂單：
  🟢 綠：指南咖哩（0 張，不用等）、指南茶飲、四維早午餐、後門滷肉飯
  🟡 黃：山下自助餐、阿嬤水餃
  🔴 紅：政大麵館、指南韓式拌飯
  ⏸ 休息中：夜貓子鹽酥雞
每家店也有幾張今天稍早已取餐的訂單（讓號碼從 1 開始往上排、也提供「實際製作時間」），
部分店家附上取餐後回饋（比預估早 / 晚幾分鐘），店家端會看到準確度統計。
"""

from datetime import timedelta

from sqlmodel import Session, SQLModel

from app.database import create_db_and_tables, engine
from app import config
from app.models import (
    MenuItem, Order, OrderFeedback, OrderItem, OrderSource, OrderStatus, PointEntry, Store, utc_now,
)
from app.services import business_date

# ---- 範例資料（SAMPLE DATA）：店名、價格、訂單、回饋皆為 demo 虛構 ----
SAMPLE_STORES = [
    {
        "name": "山下自助餐", "category": "便當", "tags": "自助餐,便宜,大碗",
        "building": "井塘樓旁", "latitude": 24.98690, "longitude": 121.57560,
        "description": "三菜一肉，現場夾菜", "avg_prep_minutes": 2,
        "menu": [("三菜一肉便當", 75), ("雞腿便當", 95), ("排骨便當", 90), ("白飯加大", 10)],
        # queue = (今天已取餐, 可取餐, 製作中, 已下單, [取餐後回饋：早(-)/晚(+)幾分鐘])
        "queue": (5, 1, 2, 4, []),  # 6 張還沒做好 × 2 分 = 12 分 → 🟡
    },
    {
        "name": "政大麵館", "category": "麵", "tags": "牛肉麵,乾麵,小菜",
        "building": "綜院地下室", "latitude": 24.98760, "longitude": 121.57660,
        "description": "牛肉麵、乾麵、小菜", "avg_prep_minutes": 4,
        "menu": [("紅燒牛肉麵", 130), ("麻醬乾麵", 60), ("餛飩湯", 50), ("燙青菜", 35)],
        "queue": (6, 2, 2, 5, [3, 2, 4, 2]),  # 7 張 × 4 分 = 28 分 → 🔴；回饋顯示通常比預估晚
    },
    {
        "name": "指南咖哩", "category": "便當", "tags": "咖哩,日式",
        "building": "藝文中心一樓", "latitude": 24.98620, "longitude": 121.57480,
        "description": "日式咖哩飯", "avg_prep_minutes": 3,
        "menu": [("豬排咖哩飯", 120), ("雞肉咖哩飯", 105), ("蔬菜咖哩飯", 90)],
        "queue": (1, 0, 0, 0, []),  # 0 張 → 不用等 🟢（今天才剛開，只有 1 張已取餐）
    },
    {
        "name": "四維早午餐", "category": "早午餐", "tags": "漢堡,蛋餅",
        "building": "四維堂對面", "latitude": 24.98580, "longitude": 121.57690,
        "description": "漢堡、蛋餅、飲料", "avg_prep_minutes": 3,
        "menu": [("起司豬排堡", 70), ("鮪魚蛋餅", 45), ("薯條", 40)],
        "queue": (4, 1, 1, 0, []),  # 1 張 × 3 分 = 3 分 → 🟢
    },
    {
        "name": "指南茶飲", "category": "飲料", "tags": "手搖,茶飲",
        "building": "行政大樓旁", "latitude": 24.98720, "longitude": 121.57400,
        "description": "手搖飲、鮮奶茶", "avg_prep_minutes": 2,
        "menu": [("珍珠奶茶", 55), ("四季春青茶", 35), ("鮮奶綠", 60)],
        "queue": (4, 0, 1, 1, []),  # 2 張 × 2 分 = 4 分 → 🟢
    },
    {
        "name": "後門滷肉飯", "category": "便當", "tags": "滷肉飯,小菜,便宜",
        "building": "政大後門", "latitude": 24.98540, "longitude": 121.57610,
        "description": "滷肉飯、控肉飯、燙青菜", "avg_prep_minutes": 2,
        "menu": [("滷肉飯", 40), ("控肉飯", 75), ("滷蛋", 15), ("燙青菜", 35), ("貢丸湯", 30)],
        "queue": (5, 1, 1, 3, [0, -1, 0, 1]),  # 4 張 × 2 分 = 8 分 → 🟢；回饋顯示預估很準（demo 時多 1 張就會變黃）
    },
    {
        "name": "指南韓式拌飯", "category": "韓式", "tags": "石鍋拌飯,辣炒雞,泡菜",
        "building": "指南路二段", "latitude": 24.98660, "longitude": 121.57330,
        "description": "石鍋拌飯、辣炒雞、韓式炸雞", "avg_prep_minutes": 5,
        "menu": [("石鍋拌飯", 140), ("辣炒雞肉飯", 125), ("泡菜豆腐鍋", 130), ("韓式炸雞（半份）", 120)],
        "queue": (4, 1, 2, 3, []),  # 5 張 × 5 分 = 25 分 → 🔴
    },
    {
        "name": "阿嬤水餃", "category": "水餃", "tags": "水餃,酸辣湯",
        "building": "道南橋旁", "latitude": 24.98800, "longitude": 121.57580,
        "description": "手工水餃、鍋貼、酸辣湯", "avg_prep_minutes": 3,
        "menu": [("豬肉水餃（10 顆）", 70), ("韭菜水餃（10 顆）", 70), ("鍋貼（8 顆）", 60), ("酸辣湯", 40)],
        "queue": (4, 1, 1, 3, [-2, -3, -2]),  # 4 張 × 3 分 = 12 分 → 🟡；回饋顯示通常比預估早
    },
    {
        # ⏸ 休息中：示範「暫停接單」的店家（is_open=False），學生端會顯示休息中
        "name": "夜貓子鹽酥雞", "category": "炸物", "tags": "鹽酥雞,宵夜",
        "building": "指南路二段", "latitude": 24.98610, "longitude": 121.57300,
        "description": "傍晚才開，午餐休息", "avg_prep_minutes": 4, "is_open": False,
        "menu": [("鹽酥雞", 75), ("甜不辣", 50), ("四季豆", 40)],
        "queue": (0, 0, 0, 0, []),  # 休息中（午餐不開），沒有訂單
    },
]

# 範例顧客的姓名與手機（虛構），輪流使用
SAMPLE_CUSTOMERS = [
    ("陳小美", "0912345678"),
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


def build_orders(store: Store, queue: tuple, now) -> tuple[list[Order], list[OrderFeedback]]:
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
        number = idx + 1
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
            # 實際製作時間 ≈ 每單分鐘（稍微上下浮動），提供「最近實際製作時間」的資料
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
            store.menu_items = [MenuItem(name=n, price=p) for n, p in menu]
            session.add(store)
            session.flush()  # 先拿到 store.id 和菜單 id，下面的訂單要用

            orders, feedbacks = build_orders(store, queue, now)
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
            order_count += len(orders)
        session.commit()
    print(f"已建立 {len(SAMPLE_STORES)} 家範例店家、{order_count} 張範例訂單 ✅")


if __name__ == "__main__":
    seed()
