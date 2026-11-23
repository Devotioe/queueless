"""
seed.py —— 放一些範例資料（店家、菜單、幾筆排隊回報）到資料庫，方便開發測試。

執行方式（在 backend/ 資料夾裡、啟用 venv 之後）：
    python seed.py
⚠️ 會先「清空」所有資料再重新建立，不要在正式環境跑！
（座標是政大校園附近的大概位置，只是範例，之後做地圖再校正。）
"""

from datetime import timedelta

from sqlmodel import Session, SQLModel

from app.database import create_db_and_tables, engine
from app.models import MenuItem, QueueReport, Store, utc_now

SAMPLE_STORES = [
    {
        "name": "山下自助餐", "category": "便當", "tags": "自助餐,便宜,大碗",
        "building": "井塘樓旁", "latitude": 24.98690, "longitude": 121.57560,
        "description": "三菜一肉，現場夾菜", "avg_prep_minutes": 2,
        "menu": [("三菜一肉便當", 75), ("雞腿便當", 95), ("排骨便當", 90), ("白飯加大", 10)],
        # 範例回報：(幾分鐘前, 排隊人數, 等待分鐘)
        "reports": [(3, 15, None), (8, None, 12)],
    },
    {
        "name": "政大麵館", "category": "麵", "tags": "牛肉麵,乾麵,小菜",
        "building": "綜院地下室", "latitude": 24.98760, "longitude": 121.57660,
        "description": "牛肉麵、乾麵、小菜", "avg_prep_minutes": 4,
        "menu": [("紅燒牛肉麵", 130), ("麻醬乾麵", 60), ("餛飩湯", 50), ("燙青菜", 35)],
        "reports": [(5, None, 25), (12, 30, None)],
    },
    {
        "name": "指南咖哩", "category": "便當", "tags": "咖哩,日式",
        "building": "藝文中心一樓", "latitude": 24.98620, "longitude": 121.57480,
        "description": "日式咖哩飯", "avg_prep_minutes": 3,
        "menu": [("豬排咖哩飯", 120), ("雞肉咖哩飯", 105), ("蔬菜咖哩飯", 90)],
        "reports": [],
    },
    {
        "name": "四維早午餐", "category": "早午餐", "tags": "漢堡,蛋餅",
        "building": "四維堂對面", "latitude": 24.98580, "longitude": 121.57690,
        "description": "漢堡、蛋餅、飲料", "avg_prep_minutes": 3,
        "menu": [("起司豬排堡", 70), ("鮪魚蛋餅", 45), ("薯條", 40)],
        "reports": [(2, 5, None)],
    },
    {
        "name": "指南茶飲", "category": "飲料", "tags": "手搖,茶飲",
        "building": "行政大樓旁", "latitude": 24.98720, "longitude": 121.57400,
        "description": "手搖飲、鮮奶茶", "avg_prep_minutes": 2,
        "menu": [("珍珠奶茶", 55), ("四季春青茶", 35), ("鮮奶綠", 60)],
        "reports": [(40, 20, None)],  # 超過 30 分鐘的舊回報：不會被採用，用來示範
    },
]


def seed() -> None:
    from app import models  # noqa: F401  （確保資料表定義已載入）

    # 刪掉所有資料表再重建 = 清空資料庫
    SQLModel.metadata.drop_all(engine)
    create_db_and_tables()

    now = utc_now()
    with Session(engine) as session:
        for data in SAMPLE_STORES:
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
    print(f"已建立 {len(SAMPLE_STORES)} 家範例店家 ✅")


if __name__ == "__main__":
    seed()
