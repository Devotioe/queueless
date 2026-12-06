"""
routers/store.py —— 店家端會用到的 API。網址都以 /store/{store_id}/... 開頭。

店家可以：暫停 / 開始接單、調整每單製作分鐘、在櫃台幫現場客人點餐（和線上訂單共用號碼）、
推進訂單狀態（已下單 → 製作中 → 可取餐；「已取餐」學生或店家誰先按都算數），並看「預估準不準」的回饋統計。

登入：有設定 SUPABASE_URL 時，只有 email 等於這家店 owner_email 的政大帳號能操作這家店
（店長在 Supabase 的 Table Editor 指定）。沒設定時任何人都能操作任何一家店，只適合本機 demo。
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlmodel import Session, select

from app.auth import CurrentUser, current_user, token_user
from app.database import get_session
from app.models import (
    CounterOrderCreate,
    MenuItem,
    MenuItemAdmin,
    MenuItemCostUpdate,
    Order,
    OrderRead,
    OrderSource,
    OrderStatus,
    OrderStatusUpdate,
    Store,
    StoreAdmin,
    StoreOpenUpdate,
    StorePrepUpdate,
    StoreRead,
    StoreReport,
)
from app.phone import normalize_name, normalize_phone
from app.reports import build_report
from app.services import advance_order, create_order, mark_picked_up, order_to_read, store_to_admin, store_to_read


def require_store_owner(
    store_id: int,
    user: CurrentUser | None = Depends(current_user),
    session: Session = Depends(get_session),
) -> None:
    """啟用登入時，確認登入的人是這家店的店長；沒啟用登入就不檢查。"""
    if user is None:
        return
    store = session.get(Store, store_id)
    if store is not None and (store.owner_email or "").lower() != user.email:
        raise HTTPException(status_code=403, detail="你的帳號不是這家店的店長")


# prefix：這個 router 裡所有網址前面都會自動加上 /store/{store_id}
# dependencies：這個 router 的每個 API 都會先跑 require_store_owner
router = APIRouter(prefix="/store/{store_id}", tags=["店家端 Store"], dependencies=[Depends(require_store_owner)])

# 不屬於某一家店的店家端 API
account_router = APIRouter(tags=["店家端 Store"])


@account_router.get("/me/stores", response_model=list[StoreRead])
def list_my_stores(user: CurrentUser | None = Depends(token_user), session: Session = Depends(get_session)):
    """
    啟用登入時：登入的帳號是哪幾家店的店長（店家端的下拉選單只顯示這些）。
    還沒被指定為店長的帳號（例如剛登入的店家 Gmail）回傳空清單，店家端會提示請管理員指定。
    """
    if user is None:
        raise HTTPException(status_code=404, detail="沒有啟用登入")
    stores = session.exec(select(Store).where(func.lower(Store.owner_email) == user.email).order_by(Store.id)).all()
    return [store_to_read(session, s) for s in stores]


def get_store_or_404(store_id: int, session: Session) -> Store:
    """小工具函式：找不到店家就直接回 404，避免每個 API 重複寫一樣的程式碼。"""
    store = session.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="找不到這家店")
    return store


@router.get("", response_model=StoreAdmin)
def get_store_admin(store_id: int, session: Session = Depends(get_session)):
    """店家後台用的店家資訊：等待時間、佇列、每單分鐘，加上「預估準不準」回饋統計。"""
    return store_to_admin(session, get_store_or_404(store_id, session))


@router.patch("/open", response_model=StoreAdmin)
def set_store_open(store_id: int, data: StoreOpenUpdate, session: Session = Depends(get_session)):
    """店家開始 / 暫停接單（線上和櫃台都會停）。"""
    store = get_store_or_404(store_id, session)
    store.is_open = data.is_open
    session.add(store)
    session.commit()
    session.refresh(store)
    return store_to_admin(session, store)


@router.patch("/prep", response_model=StoreAdmin)
def set_store_prep(store_id: int, data: StorePrepUpdate, session: Session = Depends(get_session)):
    """店家調整「每單大約幾分鐘」。"""
    store = get_store_or_404(store_id, session)
    store.avg_prep_minutes = data.avg_prep_minutes
    session.add(store)
    session.commit()
    session.refresh(store)
    return store_to_admin(session, store)


@router.get("/orders", response_model=list[OrderRead])
def list_orders(
    store_id: int,
    status: OrderStatus | None = None,  # 網址參數，例如 /store/1/orders?status=pending
    include_done: bool = False,  # 預設不顯示已取餐的訂單
    session: Session = Depends(get_session),
):
    """店家查看訂單（線上 + 櫃台混在同一個佇列），最早下單的排最前面（先來先做）。"""
    get_store_or_404(store_id, session)
    statement = select(Order).where(Order.store_id == store_id)
    if status is not None:
        statement = statement.where(Order.status == status)
    elif not include_done:
        statement = statement.where(Order.status != OrderStatus.picked_up)
    orders = session.exec(statement.order_by(Order.id)).all()
    return [order_to_read(session, o) for o in orders]


@router.post("/orders", response_model=OrderRead, status_code=201)
def create_counter_order(store_id: int, data: CounterOrderCreate, session: Session = Depends(get_session)):
    """櫃台點餐：店家幫現場客人點，回傳取餐號碼（跟線上訂單同一組號碼）。姓名和手機都選填，有填手機才集點。"""
    store = get_store_or_404(store_id, session)
    name = normalize_name(data.name, required=False)
    phone = normalize_phone(data.phone, required=False)
    order = create_order(session, store, OrderSource.counter, name, phone, data.items)
    return order_to_read(session, order)


@router.patch("/orders/{order_id}/status", response_model=OrderRead)
def update_order_status(store_id: int, order_id: int, data: OrderStatusUpdate, session: Session = Depends(get_session)):
    """更新訂單狀態。店家可以把單往前推：pending → preparing → ready；
    「已取餐」學生或店家都可以按，誰先按都算數（有留手機就加點）。"""
    get_store_or_404(store_id, session)
    order = session.get(Order, order_id)
    if order is None or order.store_id != store_id:
        raise HTTPException(status_code=404, detail="這家店沒有這張訂單")
    if data.status == OrderStatus.picked_up:
        return order_to_read(session, mark_picked_up(session, order))
    return order_to_read(session, advance_order(session, order, data.status))


# ---------------------------------------------------------------------------
# 品項成本與報表（資料只在這個後端的資料庫裡，不會傳到任何外部服務）
# ---------------------------------------------------------------------------


@router.get("/menu", response_model=list[MenuItemAdmin])
def list_menu_with_cost(store_id: int, session: Session = Depends(get_session)):
    """店家端的菜單：含單位成本（學生端的 /stores/{id}/menu 不會回傳成本）。"""
    get_store_or_404(store_id, session)
    return session.exec(select(MenuItem).where(MenuItem.store_id == store_id).order_by(MenuItem.id)).all()


@router.patch("/menu/{item_id}/cost", response_model=MenuItemAdmin)
def set_item_cost(store_id: int, item_id: int, data: MenuItemCostUpdate, session: Session = Depends(get_session)):
    """設定（或清除）某個品項的單位成本。"""
    get_store_or_404(store_id, session)
    item = session.get(MenuItem, item_id)
    if item is None or item.store_id != store_id:
        raise HTTPException(status_code=404, detail="這家店沒有這個品項")
    item.unit_cost = data.unit_cost
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


@router.get("/report", response_model=StoreReport)
def get_report(
    store_id: int,
    period: Literal["day", "month", "year"] = "day",
    date: str | None = Query(default=None, description="day=YYYY-MM-DD、month=YYYY-MM、year=YYYY；不填 = 今天 / 本月 / 本年"),
    session: Session = Depends(get_session),
):
    """營收 / 成本 / 盈餘報表。只計已取餐的訂單，成本沒設定的品項不列入盈餘。"""
    get_store_or_404(store_id, session)
    return build_report(session, store_id, period, date)
