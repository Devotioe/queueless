"""
routers/admin.py —— 管理端 API，網址都以 /admin 開頭，只有管理員帳號能用（其他人 401 / 403）。

  總覽       GET  /admin/overview
  店家管理   GET  /admin/stores        POST /admin/stores        PATCH /admin/stores/{id}
  帳號管理   GET  /admin/accounts      POST /admin/accounts      PATCH /admin/accounts/{id}
            POST /admin/accounts/{id}/password（重設密碼）
"""

import re
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlmodel import Session, select

from app.auth import account_to_read, check_password_rules, current_admin, hash_password, revoke_sessions
from app.database import get_session
from app.models import (
    Account,
    AccountRead,
    AdminAccountCreate,
    AdminAccountUpdate,
    AdminOverview,
    AdminStoreRead,
    AdminStoreWrite,
    MenuItem,
    Order,
    OrderStatus,
    PasswordReset,
    Role,
    Store,
    TopStore,
)
from app.phone import normalize_name, normalize_phone
from app.services import business_date, store_to_read

router = APIRouter(prefix="/admin", tags=["管理端 Admin"], dependencies=[Depends(current_admin)])

USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,30}$")
USERNAME_RULE = "帳號名稱只能用 3–30 個小寫英文、數字、底線、點或減號"


# ---------------------------------------------------------------------------
# 總覽
# ---------------------------------------------------------------------------


@router.get("/overview", response_model=AdminOverview)
def overview(session: Session = Depends(get_session)):
    """全站概況：今天訂單、進行中訂單、營業中店家、註冊學生、今天最熱門的店。"""
    today = business_date()
    today_orders = session.exec(select(Order).where(Order.business_date == today)).all()
    stores = session.exec(select(Store)).all()
    names = {s.id: s.name for s in stores}
    per_store = Counter(o.store_id for o in today_orders)
    revenue = Counter()
    for o in today_orders:
        if o.status == OrderStatus.picked_up:
            revenue[o.store_id] += o.total_price
    active = session.exec(
        select(func.count()).select_from(Order).where(Order.status != OrderStatus.picked_up)
    ).one()
    role_counts = Counter(session.exec(select(Account.role)).all())
    return AdminOverview(
        business_date=today,
        today_orders=len(today_orders),
        today_online_orders=sum(1 for o in today_orders if o.source == "online"),
        today_revenue=sum(revenue.values()),
        active_orders=active,
        stores_total=len(stores),
        stores_open=sum(1 for s in stores if s.is_open and not s.is_hidden),
        stores_hidden=sum(1 for s in stores if s.is_hidden),
        students_registered=role_counts.get(Role.student, 0),
        store_accounts=role_counts.get(Role.store, 0),
        top_stores=[
            TopStore(store_id=sid, name=names.get(sid, "?"), orders=n, revenue=revenue.get(sid, 0))
            for sid, n in per_store.most_common(5)
        ],
    )


# ---------------------------------------------------------------------------
# 店家管理
# ---------------------------------------------------------------------------


def admin_store_row(session: Session, store: Store, today: str | None = None) -> AdminStoreRead:
    today = today or business_date()
    base = store_to_read(session, store)
    menu_count = session.exec(select(func.count()).select_from(MenuItem).where(MenuItem.store_id == store.id)).one()
    today_count = session.exec(
        select(func.count()).select_from(Order).where(Order.store_id == store.id, Order.business_date == today)
    ).one()
    accounts = session.exec(
        select(func.count()).select_from(Account).where(Account.store_id == store.id, Account.role == Role.store)
    ).one()
    return AdminStoreRead(
        **base.model_dump(), is_hidden=store.is_hidden, menu_item_count=menu_count,
        today_order_count=today_count, account_count=accounts,
    )


def apply_store_fields(store: Store, data: AdminStoreWrite) -> None:
    fields = data.model_dump(exclude_unset=True)
    if "tags" in fields:
        tags = fields.pop("tags") or []
        store.tags = ",".join(t.strip() for t in tags if t and t.strip())
    for key in ("name", "category", "building", "description"):
        if key in fields and fields[key] is not None:
            setattr(store, key, fields.pop(key).strip())
        fields.pop(key, None)
    for key, value in fields.items():  # latitude / longitude（可以清成 null）、is_open、is_hidden
        if key in ("is_open", "is_hidden") and value is None:
            continue
        setattr(store, key, value)


@router.get("/stores", response_model=list[AdminStoreRead])
def list_stores(session: Session = Depends(get_session)):
    """所有店家（包含學生端看不到的隱藏店家）。"""
    today = business_date()
    return [admin_store_row(session, s, today) for s in session.exec(select(Store).order_by(Store.id)).all()]


@router.post("/stores", response_model=AdminStoreRead, status_code=201)
def create_store(data: AdminStoreWrite, session: Session = Depends(get_session)):
    """新增店家（菜單一開始是空的）。名稱和類別必填。"""
    if not (data.name and data.name.strip()) or not (data.category and data.category.strip()):
        raise HTTPException(status_code=422, detail="店名和類別必填")
    store = Store(name=data.name.strip(), category=data.category.strip(), building="")
    apply_store_fields(store, data)
    session.add(store)
    session.commit()
    session.refresh(store)
    return admin_store_row(session, store)


@router.patch("/stores/{store_id}", response_model=AdminStoreRead)
def update_store(store_id: int, data: AdminStoreWrite, session: Session = Depends(get_session)):
    """修改店家資料、營業中 / 休息、隱藏 / 顯示（只改有送的欄位）。"""
    store = session.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="找不到這家店")
    apply_store_fields(store, data)
    session.add(store)
    session.commit()
    session.refresh(store)
    return admin_store_row(session, store)


# ---------------------------------------------------------------------------
# 帳號管理
# ---------------------------------------------------------------------------


def normalize_login(role: Role, login: str) -> str:
    if role == Role.student:
        return normalize_phone(login, required=True)
    login = login.strip().lower()
    if not USERNAME_RE.fullmatch(login):
        raise HTTPException(status_code=422, detail=USERNAME_RULE)
    return login


def check_store_binding(session: Session, role: Role, store_id: int | None) -> int | None:
    if role != Role.store:
        return None
    if store_id is None or session.get(Store, store_id) is None:
        raise HTTPException(status_code=422, detail="店家帳號要綁定一家存在的店")
    return store_id


def get_account_or_404(session: Session, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="找不到這個帳號")
    return account


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(
    role: Role | None = None,
    q: str | None = Query(default=None, description="搜尋帳號、姓名 / 名稱"),
    session: Session = Depends(get_session),
):
    statement = select(Account)
    if role is not None:
        statement = statement.where(Account.role == role)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        digits = re.sub(r"[\s\-]", "", q.strip())
        statement = statement.where(
            or_(func.lower(Account.login).like(like), Account.display_name.like(f"%{q.strip()}%"), Account.login.like(f"%{digits}%"))
        )
    rows = session.exec(statement.order_by(Account.role, Account.id)).all()
    return [account_to_read(session, a) for a in rows]


@router.post("/accounts", response_model=AccountRead, status_code=201)
def create_account(data: AdminAccountCreate, session: Session = Depends(get_session)):
    """建立帳號（例如綁定某家店的店家帳號）。"""
    login = normalize_login(data.role, data.login)
    if session.exec(select(Account).where(Account.login == login)).first():
        raise HTTPException(status_code=409, detail="這個帳號已經存在")
    check_password_rules(data.password)
    account = Account(
        role=data.role,
        login=login,
        display_name=normalize_name(data.display_name, required=True),
        password_hash=hash_password(data.password),
        store_id=check_store_binding(session, data.role, data.store_id),
    )
    session.add(account)
    session.commit()
    session.refresh(account)
    return account_to_read(session, account)


@router.patch("/accounts/{account_id}", response_model=AccountRead)
def update_account(
    account_id: int,
    data: AdminAccountUpdate,
    session: Session = Depends(get_session),
    me: Account = Depends(current_admin),
):
    """停用 / 啟用、改角色、改名稱、改綁定的店。不能停用或降級自己（避免把自己鎖在外面）。"""
    account = get_account_or_404(session, account_id)
    fields = data.model_dump(exclude_unset=True)
    new_role = fields.get("role") or account.role
    if account.id == me.id and (fields.get("is_active") is False or new_role != Role.admin):
        raise HTTPException(status_code=400, detail="不能停用或降級自己的帳號")
    if new_role != account.role:
        if account.google_sub is not None:
            raise HTTPException(status_code=422, detail="用 Google 登入的學生帳號不能改角色")
        # 學生的帳號就是手機；換成學生時帳號必須是手機格式，反之店家 / 管理員要是帳號名稱
        if (new_role == Role.student) != bool(re.fullmatch(r"09\d{8}", account.login)):
            raise HTTPException(status_code=422, detail="學生帳號必須是手機號碼，店家 / 管理員帳號必須是英數帳號名稱")
    store_id = fields["store_id"] if "store_id" in fields else account.store_id
    account.store_id = check_store_binding(session, new_role, store_id)
    account.role = new_role
    if fields.get("display_name"):
        account.display_name = normalize_name(fields["display_name"], required=True)
    if fields.get("is_active") is not None:
        account.is_active = fields["is_active"]
        if not account.is_active:
            revoke_sessions(session, account.id)  # 停用 → 立刻登出所有裝置
    session.add(account)
    session.commit()
    session.refresh(account)
    return account_to_read(session, account)


@router.post("/accounts/{account_id}/password", status_code=204)
def reset_password(account_id: int, data: PasswordReset, session: Session = Depends(get_session)):
    """管理員重設密碼（不用舊密碼）。這個帳號所有裝置都會被登出。"""
    account = get_account_or_404(session, account_id)
    check_password_rules(data.new_password)
    account.password_hash = hash_password(data.new_password)
    session.add(account)
    revoke_sessions(session, account.id)
    session.commit()
