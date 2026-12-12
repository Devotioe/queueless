"""
database.py —— 負責「連到資料庫」這件事。

我們用 SQLite：它就是一個普通的檔案（queueless.db），不用另外安裝資料庫伺服器，
非常適合學習和做 MVP（最小可行產品）。之後想換成 PostgreSQL，通常只要改 DATABASE_URL。
"""

import os
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

# 資料庫的位置。可以用環境變數 DATABASE_URL 覆蓋，沒設定就用目前資料夾下的 queueless.db。
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./queueless.db")

# engine（引擎）是 SQLModel/SQLAlchemy 跟資料庫溝通的核心物件，整個程式只需要一個。
# check_same_thread=False：SQLite 預設只允許建立連線的那個執行緒使用它，
# 但 FastAPI 會在不同執行緒處理請求，所以要關掉這個檢查。
engine = create_engine(
    DATABASE_URL,
    echo=False,  # 改成 True 可以在終端機看到每一句實際執行的 SQL，學習時很有用！
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)


def create_db_and_tables() -> None:
    """依照 models.py 裡定義的 class，在資料庫中建立還不存在的資料表。"""
    # 一定要先 import models，SQLModel 才「知道」有哪些資料表要建立。
    from app import models  # noqa: F401

    SQLModel.metadata.create_all(engine)

    # 舊版資料庫（還有學生排隊回報、沒有取餐號碼）的欄位不一樣，create_all 不會幫忙改欄位。
    # 偵測到就提醒重建，而不是跑到一半才出現看不懂的錯誤。
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    columns = {c["name"] for c in inspector.get_columns("order")}
    if "pickup_number" not in columns or "phone" not in columns:
        raise RuntimeError("資料庫是舊版格式，請在 backend/ 執行 `python seed.py` 重建（或直接重跑 `python demo.py`）")

    # 品項成本（報表用）：舊庫沒有 unit_cost 欄位就補上，既有菜單成本留空
    if "menuitem" in inspector.get_table_names():
        mi_columns = {c["name"] for c in inspector.get_columns("menuitem")}
        if "unit_cost" not in mi_columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE menuitem ADD COLUMN unit_cost INTEGER"))
        # 品項預設製餐時間：同樣的做法，舊庫補上欄位，既有菜單留空（預估沿用店家的每單分鐘）
        if "default_prep_minutes" not in mi_columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE menuitem ADD COLUMN default_prep_minutes INTEGER"))

    # 管理端「隱藏店家」：舊庫的 store 表補上 is_hidden（預設不隱藏）。帳號 / 登入是新資料表，create_all 會自己建。
    if "store" in inspector.get_table_names():
        st_columns = {c["name"] for c in inspector.get_columns("store")}
        if "is_hidden" not in st_columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE store ADD COLUMN is_hidden BOOLEAN NOT NULL DEFAULT 0"))

    # create_all 不會幫現有的表加欄位；「不回報」需要 skipped 欄位，有舊庫就補上。
    if "orderfeedback" in inspector.get_table_names():
        fb_columns = {c["name"] for c in inspector.get_columns("orderfeedback")}
        if "skipped" not in fb_columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE orderfeedback ADD COLUMN skipped BOOLEAN NOT NULL DEFAULT 0"))

    # Google 地圖星等快照：舊庫的 store 表補上 rating / rating_count / ratings_as_of（預設空）
    if "store" in inspector.get_table_names():
        st_columns = {c["name"] for c in inspector.get_columns("store")}
        for col, sql_type in (("rating", "REAL"), ("rating_count", "INTEGER"), ("ratings_as_of", "TEXT")):
            if col not in st_columns:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE store ADD COLUMN {col} {sql_type}"))

    # 營業時間：舊庫的 store 表補上 opening_hours / hours_verified / hours_source / hours_note（既有店家留空 = 不限制，
    # 後端啟動時 seed_updates 會把範例店家的營業時間填進去；店家自己設定過的不會被蓋掉）
    if "store" in inspector.get_table_names():
        st_columns = {c["name"] for c in inspector.get_columns("store")}
        for col, ddl in (
            ("opening_hours", "TEXT"),
            ("hours_verified", "BOOLEAN NOT NULL DEFAULT 0"),
            ("hours_source", "TEXT NOT NULL DEFAULT ''"),
            ("hours_note", "TEXT NOT NULL DEFAULT ''"),
        ):
            if col not in st_columns:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE store ADD COLUMN {col} {ddl}"))

    # 政大 Google 登入：舊庫的 account 表補上 email / google_sub（各自 unique；SQLite 不能用 ALTER 直接加 UNIQUE，所以另建 unique index）
    if "account" in inspector.get_table_names():
        ac_columns = {c["name"] for c in inspector.get_columns("account")}
        for col in ("email", "google_sub"):
            if col not in ac_columns:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE account ADD COLUMN {col} VARCHAR"))
            with engine.begin() as conn:
                conn.execute(text(f"CREATE UNIQUE INDEX IF NOT EXISTS ix_account_{col} ON account ({col})"))

    # 帳號資料表是新的：舊資料庫（--keep-data）升級後還沒有任何帳號，就補上 demo 帳號，才登得進去
    from app.demo_accounts import ensure_demo_accounts

    ensure_demo_accounts(engine)

    # 舊資料庫（--keep-data）不會重跑 seed：補上後來新增的範例店家，並填入還沒有的 Google 星等快照
    from seed_updates import apply_seed_updates

    apply_seed_updates(engine)

    # 首頁「本週人氣榜」：本週還沒有榜單示範訂單就補上（--keep-data 的舊資料庫、跨週後第一次啟動都會補）
    from seed_leaderboard import ensure_week_orders

    ensure_week_orders(engine)


def get_session() -> Generator[Session, None, None]:
    """
    給 FastAPI 的「依賴注入（Dependency Injection）」用的函式。

    每個 API 請求進來時，FastAPI 會呼叫它拿到一個 Session（資料庫工作階段），
    請求處理完後，with 區塊結束，Session 會自動關閉。
    在路由函式裡寫 `session: Session = Depends(get_session)` 就能拿到它。
    """
    with Session(engine) as session:
        yield session
