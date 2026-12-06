"""
database.py —— 負責「連到資料庫」這件事。

本機開發用 SQLite：它就是一個普通的檔案（queueless.db），不用另外安裝資料庫伺服器。
部署到雲端時把環境變數 DATABASE_URL 設成 PostgreSQL（例如 Supabase）的連線網址就好，程式碼不用改。
"""

import os
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine


def _normalize_url(url: str) -> str:
    """
    Supabase / Render 給的網址是 postgres:// 或 postgresql://，
    SQLAlchemy 要寫成 postgresql+psycopg:// 才會用我們安裝的 psycopg（第 3 版）驅動程式。
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


# 資料庫的位置。可以用環境變數 DATABASE_URL 覆蓋，沒設定就用目前資料夾下的 queueless.db。
DATABASE_URL = _normalize_url(os.getenv("DATABASE_URL", "sqlite:///./queueless.db"))
IS_SQLITE = DATABASE_URL.startswith("sqlite")

# engine（引擎）是 SQLModel/SQLAlchemy 跟資料庫溝通的核心物件，整個程式只需要一個。
# check_same_thread=False：SQLite 預設只允許建立連線的那個執行緒使用它，
# 但 FastAPI 會在不同執行緒處理請求，所以要關掉這個檢查。
# pool_pre_ping=True：雲端資料庫閒置一陣子會斷線，每次借用連線前先確認還活著。
engine = create_engine(
    DATABASE_URL,
    echo=False,  # 改成 True 可以在終端機看到每一句實際執行的 SQL，學習時很有用！
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    pool_pre_ping=not IS_SQLITE,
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
    store_columns = {c["name"] for c in inspector.get_columns("store")}
    if not {"pickup_number", "phone", "email"} <= columns or "owner_email" not in store_columns:
        raise RuntimeError("資料庫是舊版格式，請在 backend/ 執行 `python seed.py` 重建（或直接重跑 `python demo.py`）")

    # 品項成本（報表用）：舊庫沒有 unit_cost 欄位就補上，既有菜單成本留空
    if "menuitem" in inspector.get_table_names():
        mi_columns = {c["name"] for c in inspector.get_columns("menuitem")}
        if "unit_cost" not in mi_columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE menuitem ADD COLUMN unit_cost INTEGER"))

    # create_all 不會幫現有的表加欄位；「不回報」需要 skipped 欄位，有舊庫就補上。
    if "orderfeedback" in inspector.get_table_names():
        fb_columns = {c["name"] for c in inspector.get_columns("orderfeedback")}
        if "skipped" not in fb_columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE orderfeedback ADD COLUMN skipped BOOLEAN NOT NULL DEFAULT FALSE"))


def get_session() -> Generator[Session, None, None]:
    """
    給 FastAPI 的「依賴注入（Dependency Injection）」用的函式。

    每個 API 請求進來時，FastAPI 會呼叫它拿到一個 Session（資料庫工作階段），
    請求處理完後，with 區塊結束，Session 會自動關閉。
    在路由函式裡寫 `session: Session = Depends(get_session)` 就能拿到它。
    """
    with Session(engine) as session:
        yield session
