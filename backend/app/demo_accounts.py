"""
demo_accounts.py —— 課堂 demo 用的預設帳號（密碼寫在 DEMO.md，只適合 demo！）

  管理員  admin / admin123
  店家    store{店家 id} / store123，例如大隻佬食堂 store6 / store123
  學生    陳小美 0912345678 / demo1234（沒有任何訂單和點數）

seed.py 每次重建資料都會建立；用 --keep-data 開舊資料庫時，如果還沒有任何帳號，啟動時也會自動補上，
這樣舊資料庫升級後一樣登得進去。種子資料裡其他虛構顧客不建帳號（他們的訂單照樣算進報表）。
"""

from sqlmodel import Session, select

from app.auth import hash_password
from app.models import Account, Role, Store

ADMIN_LOGIN, ADMIN_PASSWORD = "admin", "admin123"
STORE_PASSWORD = "store123"
DEMO_STUDENT_NAME, DEMO_STUDENT_PHONE, DEMO_STUDENT_PASSWORD = "陳小美", "0912345678", "demo1234"


def store_login(store_id: int) -> str:
    return f"store{store_id}"


def create_demo_accounts(session: Session) -> int:
    """建立還不存在的 demo 帳號，回傳新建幾個。同一個密碼的雜湊共用一次計算，seed 才不會太慢。"""
    existing = set(session.exec(select(Account.login)).all())
    store_hash = hash_password(STORE_PASSWORD)
    created = 0

    def add(**kwargs) -> None:
        nonlocal created
        if kwargs["login"] not in existing:
            session.add(Account(**kwargs))
            created += 1

    add(role=Role.admin, login=ADMIN_LOGIN, display_name="系統管理員", password_hash=hash_password(ADMIN_PASSWORD))
    for store in session.exec(select(Store).order_by(Store.id)).all():
        add(role=Role.store, login=store_login(store.id), display_name=store.name[:30], password_hash=store_hash, store_id=store.id)
    add(role=Role.student, login=DEMO_STUDENT_PHONE, display_name=DEMO_STUDENT_NAME, password_hash=hash_password(DEMO_STUDENT_PASSWORD))
    session.commit()
    return created


def ensure_demo_accounts(engine) -> None:
    """資料庫裡一個帳號都沒有（例如舊資料庫剛升級）才補 demo 帳號；已經有帳號就完全不動。"""
    with Session(engine) as session:
        if session.exec(select(Account.id)).first() is None and session.exec(select(Store.id)).first() is not None:
            create_demo_accounts(session)
