"""
seed.py —— 放一些範例資料（店家、菜單、幾筆排隊回報）到資料庫，方便開發測試。

執行方式（在 backend/ 資料夾裡、啟用 venv 之後）：
    python seed.py
⚠️ 會先「清空」所有資料再重新建立，不要在正式環境跑！
（座標是政大校園附近的大概位置，只是範例，之後做地圖再校正。）

【重要】這裡所有店家、菜單、價格、排隊回報、預購單都是「範例資料（SAMPLE DATA）」，
店名是為了 demo 虛構的，並不代表政大周邊真實的商家，也不是真實的排隊數據。

【範例資料設計】刻意做出各種狀態，demo 時一開始就能看到：
  🟢 綠：四維早午餐、指南茶飲、後門滷肉飯
  🟡 黃：山下自助餐（含 2 張進行中的預購單）、阿嬤水餃
  🔴 紅：政大麵館、指南韓式拌飯
  ⚪ 尚無資料：指南咖哩（可以示範「當第一個回報的人」）
  ⏸ 休息中：夜貓子鹽酥雞
"""

from datetime import timedelta

from sqlmodel import Session, SQLModel, select

from app.database import create_db_and_tables, engine
from app.models import MenuItem, Order, OrderItem, OrderStatus, QueueReport, Store, utc_now

# ---- 範例資料（SAMPLE DATA）：店名、價格、回報皆為 demo 虛構 ----
SAMPLE_STORES = [
    {
        # 🟡 黃：回報平均約 13.5 分 + 2 張進行中預購單（見下方 SAMPLE_ORDERS）≈ 18 分
        "name": "山下自助餐", "category": "便當", "tags": "自助餐,便宜,大碗",
        "building": "井塘樓旁", "latitude": 24.98690, "longitude": 121.57560,
        "description": "三菜一肉，現場夾菜", "avg_prep_minutes": 2,
        "menu": [("三菜一肉便當", 75), ("雞腿便當", 95), ("排骨便當", 90), ("白飯加大", 10)],
        # 範例回報：(幾分鐘前, 排隊人數, 等待分鐘)
        "reports": [(3, 15, None), (8, None, 12)],
    },
    {
        # 🔴 紅：約 28 分
        "name": "政大麵館", "category": "麵", "tags": "牛肉麵,乾麵,小菜",
        "building": "綜院地下室", "latitude": 24.98760, "longitude": 121.57660,
        "description": "牛肉麵、乾麵、小菜", "avg_prep_minutes": 4,
        "menu": [("紅燒牛肉麵", 130), ("麻醬乾麵", 60), ("餛飩湯", 50), ("燙青菜", 35)],
        "reports": [(5, None, 25), (12, 30, None)],
    },
    {
        # ⚪ 尚無資料：沒有任何回報，demo 時可以示範「當第一個回報的人」
        "name": "指南咖哩", "category": "便當", "tags": "咖哩,日式",
        "building": "藝文中心一樓", "latitude": 24.98620, "longitude": 121.57480,
        "description": "日式咖哩飯", "avg_prep_minutes": 3,
        "menu": [("豬排咖哩飯", 120), ("雞肉咖哩飯", 105), ("蔬菜咖哩飯", 90)],
        "reports": [],
    },
    {
        # 🟢 綠：約 5 分
        "name": "四維早午餐", "category": "早午餐", "tags": "漢堡,蛋餅",
        "building": "四維堂對面", "latitude": 24.98580, "longitude": 121.57690,
        "description": "漢堡、蛋餅、飲料", "avg_prep_minutes": 3,
        "menu": [("起司豬排堡", 70), ("鮪魚蛋餅", 45), ("薯條", 40)],
        "reports": [(2, 5, None)],
    },
    {
        # 🟢 綠：約 3 分；另有一筆 5 小時前的舊回報，用來示範「太舊的回報不採用」
        "name": "指南茶飲", "category": "飲料", "tags": "手搖,茶飲",
        "building": "行政大樓旁", "latitude": 24.98720, "longitude": 121.57400,
        "description": "手搖飲、鮮奶茶", "avg_prep_minutes": 2,
        "menu": [("珍珠奶茶", 55), ("四季春青茶", 35), ("鮮奶綠", 60)],
        "reports": [(4, None, 3), (300, 20, None)],
    },
    {
        # 🟢 綠：約 9 分
        "name": "後門滷肉飯", "category": "便當", "tags": "滷肉飯,小菜,便宜",
        "building": "政大後門", "latitude": 24.98540, "longitude": 121.57610,
        "description": "滷肉飯、控肉飯、燙青菜", "avg_prep_minutes": 2,
        "menu": [("滷肉飯", 40), ("控肉飯", 75), ("滷蛋", 15), ("燙青菜", 35), ("貢丸湯", 30)],
        "reports": [(6, None, 8), (15, 10, None)],
    },
    {
        # 🔴 紅：約 21 分
        "name": "指南韓式拌飯", "category": "韓式", "tags": "石鍋拌飯,辣炒雞,泡菜",
        "building": "指南路二段", "latitude": 24.98660, "longitude": 121.57330,
        "description": "石鍋拌飯、辣炒雞、韓式炸雞", "avg_prep_minutes": 5,
        "menu": [("石鍋拌飯", 140), ("辣炒雞肉飯", 125), ("泡菜豆腐鍋", 130), ("韓式炸雞（半份）", 120)],
        "reports": [(4, None, 22), (10, 20, None)],
    },
    {
        # 🟡 黃：約 12 分
        "name": "阿嬤水餃", "category": "水餃", "tags": "水餃,酸辣湯",
        "building": "道南橋旁", "latitude": 24.98800, "longitude": 121.57580,
        "description": "手工水餃、鍋貼、酸辣湯", "avg_prep_minutes": 3,
        "menu": [("豬肉水餃（10 顆）", 70), ("韭菜水餃（10 顆）", 70), ("鍋貼（8 顆）", 60), ("酸辣湯", 40)],
        "reports": [(3, None, 12)],
    },
    {
        # ⏸ 休息中：示範「暫停接單」的店家（is_open=False），學生端會顯示休息中
        "name": "夜貓子鹽酥雞", "category": "炸物", "tags": "鹽酥雞,宵夜",
        "building": "指南路二段", "latitude": 24.98610, "longitude": 121.57300,
        "description": "傍晚才開，午餐休息", "avg_prep_minutes": 4, "is_open": False,
        "menu": [("鹽酥雞", 75), ("甜不辣", 50), ("四季豆", 40)],
        "reports": [],
    },
]

# 範例預購單：(店名, 學號, 幾分鐘前下單, 狀態, [(餐點名, 數量)])
# 讓店家端的看板一開始就有東西可以點；學號是虛構的。
SAMPLE_ORDERS = [
    ("山下自助餐", "114SAMPLE01", 9, OrderStatus.ready, [("雞腿便當", 1)]),
    ("山下自助餐", "114SAMPLE02", 6, OrderStatus.preparing, [("排骨便當", 1), ("白飯加大", 1)]),
    ("山下自助餐", "114SAMPLE03", 2, OrderStatus.pending, [("三菜一肉便當", 2)]),
]


def seed() -> None:
    from app import models  # noqa: F401  （確保資料表定義已載入）

    # 刪掉所有資料表再重建 = 清空資料庫
    SQLModel.metadata.drop_all(engine)
    create_db_and_tables()

    now = utc_now()
    with Session(engine) as session:
        for sample in SAMPLE_STORES:
            data = dict(sample)  # 複製一份再 pop，才不會改到原本的範例資料
            menu = data.pop("menu")
            reports = data.pop("reports")
            store = Store(**data)  # ** 把字典展開成關鍵字參數：Store(name=..., category=..., ...)
            # 透過 Relationship 直接把菜單掛在店家底下，commit 時會一起存進去
            store.menu_items = [MenuItem(name=n, price=p) for n, p in menu]
            session.add(store)
            session.flush()  # 先拿到 store.id，下面的回報要用
            for minutes_ago, queue_length, wait_minutes in reports:
                session.add(
                    QueueReport(
                        store_id=store.id,
                        student_id="seed",
                        queue_length=queue_length,
                        wait_minutes=wait_minutes,
                        created_at=now - timedelta(minutes=minutes_ago),
                    )
                )
        session.commit()

        # 範例預購單（要等店家和菜單都存好、拿到 id 之後才能建立）
        for store_name, student_id, minutes_ago, status, lines in SAMPLE_ORDERS:
            store = session.exec(select(Store).where(Store.name == store_name)).one()
            prices = {m.name: m for m in store.menu_items}
            created = now - timedelta(minutes=minutes_ago)
            order = Order(
                store_id=store.id, student_id=student_id, status=status,
                total_price=sum(prices[n].price * q for n, q in lines),
                created_at=created, updated_at=created,
            )
            order.items = [
                OrderItem(menu_item_id=prices[n].id, name=n, unit_price=prices[n].price, quantity=q)
                for n, q in lines
            ]
            session.add(order)
        session.commit()
    print(f"已建立 {len(SAMPLE_STORES)} 家範例店家、{len(SAMPLE_ORDERS)} 張範例預購單 ✅")


if __name__ == "__main__":
    seed()
