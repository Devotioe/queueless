"""
routers/student.py —— 學生端會用到的 API。

APIRouter 就像一個「小型的 FastAPI」，我們把相關的 API 放在一起，最後在 main.py 組裝起來。
每個函式上面的 @router.get(...) / @router.post(...) 叫做「裝飾器（decorator）」，
意思是：「當有人用 GET/POST 請求這個網址時，就執行下面這個函式」。

【新設計】學生不再回報排隊人數。等待時間和紅綠燈完全由「號碼佇列」算出來；
學生取餐後可以回饋「比預估早 / 晚幾分鐘」，只用來校正預計完成時間。

TODO（之後的階段）：改用學校 Google 帳號登入，從登入資訊取得身分，
     而不是相信前端送來的姓名和手機（現在任何人都能假裝是別人）。
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app import config
from app.database import get_session
from app.phone import mask_phone, normalize_name, normalize_phone
from app.models import (
    CallingBoard,
    CrowdLevel,
    MenuItem,
    MenuItemRead,
    Order,
    OrderCreate,
    OrderFeedback,
    OrderFeedbackCreate,
    OrderFeedbackResult,
    OrderRead,
    OrderSource,
    OrderStatus,
    PointEntry,
    PointEntryRead,
    PointsSummary,
    Store,
    StoreDetail,
    StoreRead,
)
from app.recommend import Recommendations, recommend
from app.services import (
    active_orders,
    as_utc,
    create_order,
    order_to_read,
    points_balance,
    ready_numbers,
    mark_picked_up,
    store_to_detail,
    store_to_read,
)

# tags 只影響 /docs 文件頁的分類顯示
router = APIRouter(tags=["學生端 Student"])


def get_store_or_404(store_id: int, session: Session) -> Store:
    store = session.get(Store, store_id)
    if store is None:
        # HTTPException 會讓 FastAPI 回傳錯誤碼給前端，404 = 找不到
        raise HTTPException(status_code=404, detail="找不到這家店")
    return store


# ---------------------------------------------------------------------------
# 店家列表與詳細資訊（核心：點餐前先看哪裡人少）
# ---------------------------------------------------------------------------


@router.get("/stores", response_model=list[StoreRead])
def list_stores(
    # 下面這些都是「網址參數（query parameter）」，例如 /stores?category=麵&max_wait=15
    q: str | None = Query(default=None, description="搜尋店名、類別、標籤、建築"),
    category: str | None = None,
    crowd: CrowdLevel | None = Query(default=None, description="只顯示某個顏色"),
    max_wait: int | None = Query(default=None, ge=0, description="最多願意等幾分鐘"),
    open_only: bool = False,
    sort: Literal["wait", "name"] = "wait",
    session: Session = Depends(get_session),
):
    """列出店家，附上預估等待時間（號碼佇列 × 每單分鐘）和紅綠燈；可以搜尋、篩選、排序。"""
    stores = session.exec(select(Store).order_by(Store.id)).all()
    results = [store_to_read(session, s) for s in stores]

    if q:
        keyword = q.strip().lower()
        results = [
            s
            for s in results
            if keyword in f"{s.name} {s.category} {' '.join(s.tags)} {s.building} {s.description}".lower()
        ]
    if category:
        results = [s for s in results if s.category == category]
    if crowd or max_wait is not None or open_only:
        # 休息中的店不能點餐，不該出現在「人少 / 等待 ≤ N 分」的結果裡
        results = [s for s in results if s.is_open]
    if crowd:
        results = [s for s in results if s.crowd_level == crowd]
    if max_wait is not None:
        results = [s for s in results if s.estimated_wait_minutes <= max_wait]

    if sort == "wait":
        # 接單中的排前面，再依等待時間由短到長
        results.sort(key=lambda s: (not s.is_open, s.estimated_wait_minutes, s.name))
    else:
        results.sort(key=lambda s: s.name)
    return results


@router.get("/recommendations", response_model=Recommendations)
def get_recommendations(
    phone: str | None = Query(default=None, description="學生手機；沒給或沒有點餐紀錄就走冷啟動（人氣 + 不用等）"),
    lat: float | None = Query(default=None, ge=-90, le=90, description="使用者緯度（選填；沒給就用政大正門當參考點）"),
    lng: float | None = Query(default=None, ge=-180, le=180),
    hour: int | None = Query(default=None, ge=0, le=23, description="測試 / demo 用：假裝現在是幾點（台灣時間）"),
    session: Session = Depends(get_session),
):
    """為你推薦：規則式加權打分（等待、距離、時段、口味）。公式寫在 app/recommend.py 最上面。"""
    try:
        normalized = normalize_phone(phone)
    except HTTPException:
        normalized = None  # 手機格式不對就當作沒登入，走冷啟動，不要回 422
    return recommend(session, normalized, lat, lng, hour)


@router.get("/categories", response_model=list[str])
def list_categories(session: Session = Depends(get_session)):
    """所有店家類別（給前端的篩選下拉選單用）。"""
    return sorted(set(session.exec(select(Store.category)).all()))


@router.get("/stores/{store_id}", response_model=StoreDetail)
def get_store(store_id: int, session: Session = Depends(get_session)):
    """單一店家的詳細資訊 + 現在叫到的號碼。"""
    return store_to_detail(session, get_store_or_404(store_id, session))


@router.get("/stores/{store_id}/menu", response_model=list[MenuItemRead])
def get_menu(store_id: int, session: Session = Depends(get_session)):
    """某家店的菜單。"""
    get_store_or_404(store_id, session)
    statement = select(MenuItem).where(MenuItem.store_id == store_id).order_by(MenuItem.id)
    return session.exec(statement).all()


@router.get("/stores/{store_id}/calling", response_model=CallingBoard)
def get_calling_board(store_id: int, session: Session = Depends(get_session)):
    """叫號螢幕：製作中的號碼、請取餐的號碼（公開資訊，不含個人資料）。"""
    store = get_store_or_404(store_id, session)
    info = store_to_read(session, store)
    return CallingBoard(
        store_id=store.id,
        store_name=store.name,
        is_open=store.is_open,
        preparing_numbers=[o.pickup_number for o in active_orders(session, store.id)],
        ready_numbers=ready_numbers(session, store.id),
        estimated_wait_minutes=info.estimated_wait_minutes,
        actual_avg_wait_minutes=info.actual_avg_wait_minutes,
        crowd_level=info.crowd_level,
    )


# ---------------------------------------------------------------------------
# 線上點餐（和現場櫃台共用同一組取餐號碼）
# ---------------------------------------------------------------------------


@router.post("/orders", response_model=OrderRead, status_code=201)
def create_online_order(data: OrderCreate, session: Session = Depends(get_session)):
    """學生線上點餐，回傳取餐號碼、前面幾張單、預計幾點好。姓名和手機必填。"""
    store = get_store_or_404(data.store_id, session)
    name = normalize_name(data.name, required=True)
    phone = normalize_phone(data.phone, required=True)
    order = create_order(session, store, OrderSource.online, name, phone, data.items)
    return order_to_read(session, order)


@router.get("/orders/{order_id}", response_model=OrderRead)
def get_order(order_id: int, session: Session = Depends(get_session)):
    """查詢訂單狀態。前端每隔幾秒呼叫一次（polling），看看做好了沒。"""
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="找不到這張訂單")
    return order_to_read(session, order)


@router.post("/orders/{order_id}/pickup", response_model=OrderRead)
def confirm_pickup(order_id: int, session: Session = Depends(get_session)):
    """學生自己按「我已取餐」。店家也可以在看板按「已取餐」，誰先按都算數。"""
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="找不到這張訂單")
    return order_to_read(session, mark_picked_up(session, order))


@router.post("/orders/{order_id}/feedback", response_model=OrderFeedbackResult, status_code=201)
def give_feedback(order_id: int, data: OrderFeedbackCreate, session: Session = Depends(get_session)):
    """
    取餐後回饋：實際比預估早（負數）或晚（正數）幾分鐘，0 = 很準；或 skipped=True 表示不回報。
    每張訂單只能回饋或略過一次。數字只拿來校正「預計完成時間」，略過的不加點、不列入校正。
    """
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="找不到這張訂單")
    if OrderStatus(order.status) != OrderStatus.picked_up:
        raise HTTPException(status_code=409, detail="取餐之後才能回饋喔")
    if session.exec(select(OrderFeedback).where(OrderFeedback.order_id == order.id)).first():
        raise HTTPException(status_code=409, detail="這張訂單已經回饋過了，謝謝！")

    if data.skipped:
        session.add(OrderFeedback(order_id=order.id, store_id=order.store_id, delta_minutes=0, skipped=True, points_awarded=0))
        session.commit()
        return OrderFeedbackResult(
            order=order_to_read(session, order),
            points_awarded=0,
            points_balance=points_balance(session, order.phone) if order.phone else None,
            message="已跳過回報",
        )

    if data.delta_minutes is None:
        raise HTTPException(status_code=400, detail="請選擇早或晚幾分鐘")
    if data.delta_minutes not in config.feedback_allowed_deltas():
        raise HTTPException(status_code=400, detail="請從選單選擇分鐘數")

    award = config.POINTS_PER_FEEDBACK if order.phone else 0
    session.add(OrderFeedback(order_id=order.id, store_id=order.store_id, delta_minutes=data.delta_minutes, skipped=False, points_awarded=award))
    if award:
        session.add(PointEntry(phone=order.phone, delta=award, reason="eta_feedback", order_id=order.id))
    session.commit()  # 回饋和點數「一起」寫入（交易 transaction）

    if data.delta_minutes < 0:
        what = f"比預估早 {-data.delta_minutes} 分鐘"
    elif data.delta_minutes > 0:
        what = f"比預估晚 {data.delta_minutes} 分鐘"
    else:
        what = "跟預估差不多"
    message = f"感謝回饋（{what}）！" + (f"獲得 {award} 點" if award else "")
    return OrderFeedbackResult(
        order=order_to_read(session, order),
        points_awarded=award,
        points_balance=points_balance(session, order.phone) if order.phone else None,
        message=message,
    )


@router.get("/customers/{phone}/points", response_model=PointsSummary)
def get_points(phone: str, session: Session = Depends(get_session)):
    """用手機號碼查詢點數餘額、可折抵金額、最近 20 筆紀錄。"""
    phone = normalize_phone(phone, required=True)
    balance = points_balance(session, phone)
    entries = session.exec(
        select(PointEntry).where(PointEntry.phone == phone).order_by(PointEntry.id.desc()).limit(20)
    ).all()
    return PointsSummary(
        phone=phone,
        phone_masked=mask_phone(phone) or "",
        balance=balance,
        # // 是「整數除法」：例如 32 // 15 = 2，代表可以換 2 次折抵
        discount_ntd=(balance // config.POINTS_PER_DISCOUNT) * config.DISCOUNT_NTD,
        points_per_discount=config.POINTS_PER_DISCOUNT,
        discount_unit_ntd=config.DISCOUNT_NTD,
        points_per_order=config.POINTS_PER_ORDER,
        history=[PointEntryRead(delta=e.delta, reason=e.reason, created_at=as_utc(e.created_at)) for e in entries],
    )


@router.get("/customers/{phone}/orders", response_model=list[OrderRead])
def list_customer_orders(phone: str, session: Session = Depends(get_session)):
    """用手機號碼查出「我的訂單」（最近 20 張，新的在前）。"""
    phone = normalize_phone(phone, required=True)
    orders = session.exec(
        select(Order).where(Order.phone == phone).order_by(Order.id.desc()).limit(20)
    ).all()
    return [order_to_read(session, o) for o in orders]
