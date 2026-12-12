"""
routers/store.py —— 店家端會用到的 API。網址都以 /store/{store_id}/... 開頭。

店家可以：暫停 / 開始接單、調整每單製作分鐘、在櫃台幫現場客人點餐（和線上訂單共用號碼）、
推進訂單狀態（已下單 → 製作中 → 可取餐；「已取餐」學生或店家誰先按都算數），並看「預估準不準」的回饋統計。

🔒 每一個 /store/{store_id}/... 都要登入（Authorization: Bearer <token>）：
   店家帳號只能管自己綁定的那家店，管理員可以看任何一家；沒登入 401，別家店 403（見 app/auth.py 的 store_access）。
   叫號螢幕用的是學生端的公開 API GET /stores/{id}/calling（只有號碼、沒有個資），所以投影不用登入。
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.auth import store_access, store_financials_access
from app.database import get_session
from app.models import (
    Account,
    Role,
    CounterOrderCreate,
    MenuItem,
    MenuItemAdmin,
    MenuItemCostUpdate,
    MenuItemPrepUpdate,
    Order,
    OrderRead,
    OrderSource,
    OrderStatus,
    OrderStatusUpdate,
    Store,
    StoreAdmin,
    StoreHoursUpdate,
    StoreOpenUpdate,
    StoreReport,
)
from app.hours import dump_hours, validate_hours
from app.phone import normalize_name, normalize_phone
from app.reports import build_report
from app.services import (
    advance_order,
    create_order,
    item_prep_averages_30d,
    mark_picked_up,
    order_to_read,
    store_to_admin,
)

# prefix：這個 router 裡所有網址前面都會自動加上 /store/{store_id}
# dependencies：這個 router 底下每一個 API 都會先跑 store_access（檢查登入 + 是不是這家店）
router = APIRouter(prefix="/store/{store_id}", tags=["店家端 Store"], dependencies=[Depends(store_access)])


def get_store_or_404(store_id: int, session: Session) -> Store:
    """小工具函式：找不到店家就直接回 404，避免每個 API 重複寫一樣的程式碼。"""
    store = session.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="找不到這家店")
    return store


@router.get("", response_model=StoreAdmin)
def get_store_admin(store_id: int, session: Session = Depends(get_session)):
    """店家後台用的店家資訊：系統預估等待、過去實際平均、佇列，加上「預估準不準」回饋統計。"""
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


@router.put("/hours", response_model=StoreAdmin)
def set_store_hours(
    store_id: int,
    data: StoreHoursUpdate,
    session: Session = Depends(get_session),
    account: Account = Depends(store_access),
):
    """店家設定自己的每週營業時間（管理員只能看，不能改）。傳 opening_hours=null 表示清除（= 不限制點餐）。
    格式見 app/hours.py：每天可以有多段、公休 = 空陣列、結束比開始早 = 跨午夜。"""
    if account.role != Role.store:
        raise HTTPException(status_code=403, detail="營業時間只有店家自己能改（管理員只能查看）")
    store = get_store_or_404(store_id, session)
    if data.opening_hours is None:
        store.opening_hours = None
        store.hours_verified = False
        store.hours_source = ""
    else:
        try:
            store.opening_hours = dump_hours(validate_hours(data.opening_hours))
        except ValueError as err:
            raise HTTPException(status_code=422, detail=str(err)) from err
        store.hours_verified = True  # 店家自己填的就是最準的
        store.hours_source = "店家自行設定"
    if data.hours_note is not None:
        store.hours_note = data.hours_note.strip()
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
def create_counter_order(
    store_id: int,
    data: CounterOrderCreate,
    session: Session = Depends(get_session),
    account: Account = Depends(store_access),
):
    """櫃台點餐：店家幫現場客人點，回傳取餐號碼（跟線上訂單同一組號碼）。姓名和手機都選填，有填手機才集點。

    營業規則：店家按了「暫停接單」就不能點（線上、櫃台都停）。店家本人（店家帳號）的櫃台點餐不受「營業時間」限制——
    人已經在店裡、客人就站在櫃台，收不收由店家決定；管理員代點則照營業時間擋（409）。"""
    store = get_store_or_404(store_id, session)
    name = normalize_name(data.name, required=False)
    phone = normalize_phone(data.phone, required=False)
    order = create_order(
        session, store, OrderSource.counter, name, phone, data.items,
        enforce_hours=account.role != Role.store,
    )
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
# 品項設定（成本、預設製餐時間）與報表（資料只在這個後端的資料庫裡，不會傳到任何外部服務）
# ---------------------------------------------------------------------------


def menu_admin_rows(session: Session, store_id: int) -> list[MenuItemAdmin]:
    items = session.exec(select(MenuItem).where(MenuItem.store_id == store_id).order_by(MenuItem.id)).all()
    averages = item_prep_averages_30d(session, store_id)
    rows = []
    for item in items:
        avg, count = averages.get(item.id, (None, 0))
        rows.append(
            MenuItemAdmin(
                id=item.id,
                store_id=item.store_id,
                name=item.name,
                price=item.price,
                is_available=item.is_available,
                unit_cost=item.unit_cost,
                default_prep_minutes=item.default_prep_minutes,
                avg_prep_minutes_30d=avg,
                prep_sample_count=count,
            )
        )
    return rows


def menu_admin_row(session: Session, item: MenuItem) -> MenuItemAdmin:
    return next(r for r in menu_admin_rows(session, item.store_id) if r.id == item.id)


def get_store_item_or_404(store_id: int, item_id: int, session: Session) -> MenuItem:
    get_store_or_404(store_id, session)
    item = session.get(MenuItem, item_id)
    if item is None or item.store_id != store_id:
        raise HTTPException(status_code=404, detail="這家店沒有這個品項")
    return item


@router.get("/menu", response_model=list[MenuItemAdmin])
def list_menu_with_cost(
    store_id: int, session: Session = Depends(get_session), account: Account = Depends(store_access)
):
    """店家端的菜單：含單位成本、預設製餐時間、近 30 天實際平均出餐時間與樣本數
    （學生端的 /stores/{id}/menu 不會回傳這些）。"""
    get_store_or_404(store_id, session)
    rows = menu_admin_rows(session, store_id)
    if account.role != Role.store:  # 管理員：成本是店家的財務資料，不回傳
        rows = [r.model_copy(update={"unit_cost": None}) for r in rows]
    return rows


@router.patch("/menu/{item_id}/cost", response_model=MenuItemAdmin, dependencies=[Depends(store_financials_access)])
def set_item_cost(store_id: int, item_id: int, data: MenuItemCostUpdate, session: Session = Depends(get_session)):
    """設定（或清除）某個品項的單位成本。"""
    item = get_store_item_or_404(store_id, item_id, session)
    item.unit_cost = data.unit_cost
    session.add(item)
    session.commit()
    session.refresh(item)
    return menu_admin_row(session, item)


@router.patch("/menu/{item_id}/prep", response_model=MenuItemAdmin)
def set_item_prep(
    store_id: int,
    item_id: int,
    data: MenuItemPrepUpdate,
    session: Session = Depends(get_session),
    account: Account = Depends(store_access),
):
    """設定（或清除）某個品項的預設製餐時間（分鐘）。設定後，含這個品項的訂單預估會用它來算。"""
    item = get_store_item_or_404(store_id, item_id, session)
    item.default_prep_minutes = data.default_prep_minutes
    session.add(item)
    session.commit()
    session.refresh(item)
    row = menu_admin_row(session, item)
    return row if account.role == Role.store else row.model_copy(update={"unit_cost": None})


@router.get("/report", response_model=StoreReport, dependencies=[Depends(store_financials_access)])
def get_report(
    store_id: int,
    period: Literal["day", "month", "year"] = "day",
    date: str | None = Query(default=None, description="day=YYYY-MM-DD、month=YYYY-MM、year=YYYY；不填 = 今天 / 本月 / 本年"),
    session: Session = Depends(get_session),
):
    """營收 / 成本 / 盈餘報表。只計已取餐的訂單，成本沒設定的品項不列入盈餘。"""
    get_store_or_404(store_id, session)
    return build_report(session, store_id, period, date)
