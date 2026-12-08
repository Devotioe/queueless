"""
routers/student.py —— 學生端會用到的 API。

APIRouter 就像一個「小型的 FastAPI」，我們把相關的 API 放在一起，最後在 main.py 組裝起來。
每個函式上面的 @router.get(...) / @router.post(...) 叫做「裝飾器（decorator）」，
意思是：「當有人用 GET/POST 請求這個網址時，就執行下面這個函式」。

【新設計】學生不再回報排隊人數。等待時間和紅綠燈完全由「號碼佇列」算出來；
學生取餐後可以回饋「比預估早 / 晚幾分鐘」，只用來校正預計完成時間。

登入：有設定 SUPABASE_URL 時，點餐、取餐、回饋、查點數都要用政大 Google 帳號登入，
身分（姓名、email）來自登入資訊；沒設定時跟以前一樣，相信前端送來的姓名和手機（只適合本機 demo）。
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app import config
from app.auth import CurrentUser, current_user, login_required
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
from app.services import (
    active_orders,
    as_utc,
    award_points,
    create_order,
    order_points_balance,
    order_to_read,
    points_balance,
    points_owner_clause,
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


def get_my_order_or_404(order_id: int, user: CurrentUser | None, session: Session) -> Order:
    """找訂單；啟用登入時只能操作自己的訂單。"""
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="找不到這張訂單")
    if user is not None and order.email != user.email:
        raise HTTPException(status_code=403, detail="這不是你的訂單")
    return order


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
        crowd_level=info.crowd_level,
    )


# ---------------------------------------------------------------------------
# 線上點餐（和現場櫃台共用同一組取餐號碼）
# ---------------------------------------------------------------------------


@router.post("/orders", response_model=OrderRead, status_code=201)
def create_online_order(
    data: OrderCreate,
    user: CurrentUser | None = Depends(current_user),
    session: Session = Depends(get_session),
):
    """學生線上點餐，回傳取餐號碼、前面幾張單、預計幾點好。
    沒啟用登入時姓名和手機必填；啟用登入時用政大 Google 帳號的姓名和 email。"""
    store = get_store_or_404(data.store_id, session)
    if user is not None:
        if not user.is_student:
            raise HTTPException(status_code=403, detail="線上點餐限政大學生帳號")
        order = create_order(session, store, OrderSource.online, user.name, None, data.items, email=user.email)
    else:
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
def confirm_pickup(
    order_id: int,
    user: CurrentUser | None = Depends(current_user),
    session: Session = Depends(get_session),
):
    """學生自己按「我已取餐」。店家也可以在看板按「已取餐」，誰先按都算數。"""
    order = get_my_order_or_404(order_id, user, session)
    return order_to_read(session, mark_picked_up(session, order))


@router.post("/orders/{order_id}/feedback", response_model=OrderFeedbackResult, status_code=201)
def give_feedback(
    order_id: int,
    data: OrderFeedbackCreate,
    user: CurrentUser | None = Depends(current_user),
    session: Session = Depends(get_session),
):
    """
    取餐後回饋：實際比預估早（負數）或晚（正數）幾分鐘，0 = 很準；或 skipped=True 表示不回報。
    每張訂單只能回饋或略過一次。數字只拿來校正「預計完成時間」，略過的不加點、不列入校正。
    """
    order = get_my_order_or_404(order_id, user, session)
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
            points_balance=order_points_balance(session, order),
            message="已跳過回報",
        )

    if data.delta_minutes is None:
        raise HTTPException(status_code=400, detail="請選擇早或晚幾分鐘")
    if data.delta_minutes not in config.feedback_allowed_deltas():
        raise HTTPException(status_code=400, detail="請從選單選擇分鐘數")

    award = award_points(session, order, config.POINTS_PER_FEEDBACK, "eta_feedback")
    session.add(OrderFeedback(order_id=order.id, store_id=order.store_id, delta_minutes=data.delta_minutes, skipped=False, points_awarded=award))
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
        points_balance=order_points_balance(session, order),
        message=message,
    )


def points_summary(session: Session, *, phone: str | None = None, email: str | None = None) -> PointsSummary:
    """點數餘額、可折抵金額、最近 20 筆紀錄（用手機或 email 查）。"""
    balance = points_balance(session, phone=phone, email=email)
    entries = session.exec(
        select(PointEntry)
        .where(points_owner_clause(phone=phone, email=email))
        .order_by(PointEntry.id.desc())
        .limit(20)
    ).all()
    return PointsSummary(
        phone=phone,
        phone_masked=mask_phone(phone),
        email=email,
        balance=balance,
        # // 是「整數除法」：例如 32 // 15 = 2，代表可以換 2 次折抵
        discount_ntd=(balance // config.POINTS_PER_DISCOUNT) * config.DISCOUNT_NTD,
        points_per_discount=config.POINTS_PER_DISCOUNT,
        discount_unit_ntd=config.DISCOUNT_NTD,
        points_per_order=config.POINTS_PER_ORDER,
        history=[PointEntryRead(delta=e.delta, reason=e.reason, created_at=as_utc(e.created_at)) for e in entries],
    )


def recent_orders(session: Session, where) -> list[OrderRead]:
    """「我的訂單」：最近 20 張，新的在前。"""
    orders = session.exec(select(Order).where(where).order_by(Order.id.desc()).limit(20)).all()
    return [order_to_read(session, o) for o in orders]


@router.get("/customers/{phone}/points", response_model=PointsSummary)
def get_points(phone: str, session: Session = Depends(get_session)):
    """沒啟用登入時：用手機號碼查詢點數。"""
    return points_summary(session, phone=normalize_phone(phone, required=True))


@router.get("/customers/{phone}/orders", response_model=list[OrderRead])
def list_customer_orders(phone: str, session: Session = Depends(get_session)):
    """沒啟用登入時：用手機號碼查出「我的訂單」。"""
    return recent_orders(session, Order.phone == normalize_phone(phone, required=True))


@router.get("/me/points", response_model=PointsSummary)
def get_my_points(user: CurrentUser = Depends(login_required), session: Session = Depends(get_session)):
    """啟用登入時：目前登入的學生的點數。"""
    return points_summary(session, email=user.email)


@router.get("/me/orders", response_model=list[OrderRead])
def list_my_orders(user: CurrentUser = Depends(login_required), session: Session = Depends(get_session)):
    """啟用登入時：目前登入的學生的「我的訂單」。"""
    return recent_orders(session, Order.email == user.email)
