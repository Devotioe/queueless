"""
routers/store.py —— 店家端會用到的 API。網址都以 /store/{store_id}/... 開頭。

TODO（之後的階段）：加上店家登入驗證，確認「你真的是這家店」。
     ⚠️ 現在任何人都能操作任何一家店，只適合開發測試。
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.models import (
    NEXT_STATUS,
    Order,
    OrderRead,
    OrderStatus,
    OrderStatusUpdate,
    Store,
    StoreCrowdUpdate,
    StoreOpenUpdate,
    StoreRead,
    utc_now,
)
from app.services import order_to_read, store_to_read

# prefix：這個 router 裡所有網址前面都會自動加上 /store/{store_id}
router = APIRouter(prefix="/store/{store_id}", tags=["店家端 Store"])


def get_store_or_404(store_id: int, session: Session) -> Store:
    """小工具函式：找不到店家就直接回 404，避免每個 API 重複寫一樣的程式碼。"""
    store = session.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="找不到這家店")
    return store


@router.patch("/open", response_model=StoreRead)
def set_store_open(store_id: int, data: StoreOpenUpdate, session: Session = Depends(get_session)):
    """店家開始 / 暫停營業接單。"""
    store = get_store_or_404(store_id, session)
    store.is_open = data.is_open
    session.add(store)
    session.commit()
    session.refresh(store)
    return store_to_read(session, store)


@router.patch("/crowd", response_model=StoreRead)
def set_store_crowd(store_id: int, data: StoreCrowdUpdate, session: Session = Depends(get_session)):
    """
    店家手動設定「現在大約要等幾分鐘」。
    設定後 30 分鐘內優先採用店家的數字；傳 {"wait_minutes": null} 可以清除。
    """
    store = get_store_or_404(store_id, session)
    store.manual_wait_minutes = data.wait_minutes
    store.manual_wait_updated_at = utc_now() if data.wait_minutes is not None else None
    session.add(store)
    session.commit()
    session.refresh(store)
    return store_to_read(session, store)


@router.get("/orders", response_model=list[OrderRead])
def list_orders(
    store_id: int,
    status: OrderStatus | None = None,  # 網址參數，例如 /store/1/orders?status=pending
    include_done: bool = False,  # 預設不顯示已取餐的訂單
    session: Session = Depends(get_session),
):
    """店家查看預購訂單，最早下單的排最前面（先來先做）。"""
    get_store_or_404(store_id, session)
    statement = select(Order).where(Order.store_id == store_id)
    if status is not None:
        statement = statement.where(Order.status == status)
    elif not include_done:
        statement = statement.where(Order.status != OrderStatus.picked_up)
    orders = session.exec(statement.order_by(Order.id)).all()
    return [order_to_read(session, o) for o in orders]


@router.patch("/orders/{order_id}/status", response_model=OrderRead)
def update_order_status(
    store_id: int, order_id: int, data: OrderStatusUpdate, session: Session = Depends(get_session)
):
    """更新訂單狀態，只能往下一步走：pending → preparing → ready → picked_up"""
    get_store_or_404(store_id, session)
    order = session.get(Order, order_id)
    if order is None or order.store_id != store_id:
        raise HTTPException(status_code=404, detail="這家店沒有這張訂單")

    current = OrderStatus(order.status)
    expected = NEXT_STATUS.get(current)
    if data.status != expected:
        raise HTTPException(
            status_code=409,
            detail=f"訂單目前是 {current.value}，下一步只能是 {expected.value if expected else '（已完成）'}",
        )

    order.status = data.status
    order.updated_at = utc_now()
    session.add(order)
    session.commit()
    session.refresh(order)
    return order_to_read(session, order)
