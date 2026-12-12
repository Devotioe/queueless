"""
routers/student.py —— 學生端會用到的 API。

APIRouter 就像一個「小型的 FastAPI」，我們把相關的 API 放在一起，最後在 main.py 組裝起來。
每個函式上面的 @router.get(...) / @router.post(...) 叫做「裝飾器（decorator）」，
意思是：「當有人用 GET/POST 請求這個網址時，就執行下面這個函式」。

【新設計】學生不再回報排隊人數。等待時間和紅綠燈完全由「號碼佇列」算出來；
學生取餐後可以回饋「比預估早 / 晚幾分鐘」，只用來校正預計完成時間。

🔒 登入：瀏覽店家、菜單、地圖、推薦、叫號螢幕都是公開的；
   點餐、查自己的訂單 / 點數、按已取餐、回饋都要用學生帳號登入，身分以 token 為準
   （姓名、手機直接取自帳號，不相信前端送來的值）。
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlmodel import Session, select

from app import config
from app.ai_recommend import AiRecommendations, AiRequest, ai_recommend
from app.auth import PHONE_REQUIRED, account_phone, current_account, current_student, optional_account
from app.database import get_session
from app.phone import mask_phone, normalize_name, normalize_phone
from app.models import (
    Account,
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
    Role,
    Store,
    StoreDetail,
    StoreRead,
)
from app.preferences import load_prefs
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
    if store is None or store.is_hidden:  # 被管理員隱藏的店，學生端當作不存在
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
    stores = session.exec(select(Store).where(Store.is_hidden == False).order_by(Store.id)).all()  # noqa: E712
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
        results = [s for s in results if s.open_now]
    if crowd:
        results = [s for s in results if s.crowd_level == crowd]
    if max_wait is not None:
        results = [s for s in results if s.estimated_wait_minutes <= max_wait]

    if sort == "wait":
        # 接單中的排前面，再依等待時間由短到長
        results.sort(key=lambda s: (not s.open_now, s.estimated_wait_minutes, s.name))
    else:
        results.sort(key=lambda s: s.name)
    return results


@router.get("/recommendations", response_model=Recommendations)
def get_recommendations(
    phone: str | None = Query(default=None, description="（只有管理員可用）指定學生手機；一般學生一律用登入帳號，沒登入就走冷啟動"),
    lat: float | None = Query(default=None, ge=-90, le=90, description="使用者緯度（選填；沒給就用政大正門當參考點）"),
    lng: float | None = Query(default=None, ge=-180, le=180),
    hour: int | None = Query(default=None, ge=0, le=23, description="測試 / demo 用：假裝現在是幾點（台灣時間）"),
    session: Session = Depends(get_session),
    account: Account | None = Depends(optional_account),
):
    """為你推薦：規則式加權打分（等待、距離、時段、口味）。公式寫在 app/recommend.py 最上面。
    有登入學生帳號就用他的點餐紀錄；沒登入走冷啟動。別人的口味不公開，所以 phone 參數只有管理員能用。"""
    normalized, prefs = _rec_context(session, account, phone)
    return recommend(session, normalized, lat, lng, hour, prefs)


def _rec_context(session: Session, account: Account | None, phone: str | None):
    """推薦要用的身分：(點餐紀錄的手機, 口味偏好)。學生一律用登入帳號；管理員可以指定手機；沒登入走冷啟動。"""
    normalized = None
    if account is not None and account.role == Role.student:
        normalized = account_phone(account)
    elif account is not None and account.role == Role.admin:
        try:
            normalized = normalize_phone(phone)
        except HTTPException:
            normalized = None  # 手機格式不對就走冷啟動，不要回 422
    # 學生登入了就帶入他的口味偏好（小問卷）；沒登入 / 沒填就和以前一樣
    prefs = load_prefs(session, account.id) if account is not None and account.role == Role.student else None
    return normalized, prefs


@router.post("/recommendations/ai", response_model=AiRecommendations)
def post_ai_recommendations(
    body: AiRequest,
    request: Request,
    session: Session = Depends(get_session),
    account: Account | None = Depends(optional_account),
):
    """AI 推薦：規則式打分先選候選店家，再請 OpenAI 重排並寫理由（可帶一句自由文字需求，例如「想吃熱的、100 塊以內、不要排隊」）。
    沒設定 OPENAI_API_KEY、逾時、出錯、被限流時，會安靜地回傳規則式結果（ai_used = false + fallback_reason），不會報錯。
    流程與設定見 app/ai_recommend.py。"""
    normalized, prefs = _rec_context(session, account, None)
    if body.lat is not None and not -90 <= body.lat <= 90 or body.lng is not None and not -180 <= body.lng <= 180:
        body.lat = body.lng = None
    if body.hour is not None and not 0 <= body.hour <= 23:
        body.hour = None
    client = request.client.host if request.client else "unknown"
    return ai_recommend(session, account, f"ip:{client}", body, prefs, normalized)


@router.get("/categories", response_model=list[str])
def list_categories(session: Session = Depends(get_session)):
    """所有店家類別（給前端的篩選下拉選單用）。"""
    return sorted(set(session.exec(select(Store.category).where(Store.is_hidden == False)).all()))  # noqa: E712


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
        is_open=info.open_now,  # 叫號螢幕的「休息中」：暫停接單或不在營業時間
        preparing_numbers=[o.pickup_number for o in active_orders(session, store.id)],
        ready_numbers=ready_numbers(session, store.id),
        estimated_wait_minutes=info.estimated_wait_minutes,
        actual_avg_wait_minutes=info.actual_avg_wait_minutes,
        crowd_level=info.crowd_level,
    )


# ---------------------------------------------------------------------------
# 線上點餐（和現場櫃台共用同一組取餐號碼）
# ---------------------------------------------------------------------------


def own_order_or_404(order_id: int, account: Account, session: Session) -> Order:
    """學生只能看 / 操作自己的訂單（訂單手機 = 帳號手機）；管理員、該店的店家帳號也可以看。
    別人的訂單一律回 404，不透露「這張單存在」。"""
    order = session.get(Order, order_id)
    allowed = order is not None and (
        (account.role == Role.student and account_phone(account) is not None and order.phone == account_phone(account))
        or account.role == Role.admin
        or (account.role == Role.store and account.store_id == order.store_id)
    )
    if not allowed:
        raise HTTPException(status_code=404, detail="找不到這張訂單")
    return order


def own_phone(phone: str, account: Account) -> str:
    """/customers/{phone}/... 只能查自己的手機（管理員可以查任何人）。"""
    phone = normalize_phone(phone, required=True)
    if account.role == Role.admin or (account.role == Role.student and account_phone(account) == phone):
        return phone
    raise HTTPException(status_code=403, detail="只能查自己的資料")


@router.post("/orders", response_model=OrderRead, status_code=201)
def create_online_order(
    data: OrderCreate,
    session: Session = Depends(get_session),
    account: Account = Depends(current_student),
):
    """學生線上點餐（要登入學生帳號），回傳取餐號碼、前面幾張單、預計幾點好。姓名和手機用帳號的。"""
    store = get_store_or_404(data.store_id, session)
    name = normalize_name(account.display_name, required=True)
    phone = account_phone(account)
    if phone is None:  # 用 Google 登入、還沒設手機：訂單和點數靠手機，要先設
        raise HTTPException(status_code=409, detail=PHONE_REQUIRED)
    order = create_order(session, store, OrderSource.online, name, phone, data.items)
    return order_to_read(session, order)


@router.get("/orders/{order_id}", response_model=OrderRead)
def get_order(order_id: int, session: Session = Depends(get_session), account: Account = Depends(current_account)):
    """查詢自己的訂單狀態。前端每隔幾秒呼叫一次（polling），看看做好了沒。"""
    return order_to_read(session, own_order_or_404(order_id, account, session))


@router.post("/orders/{order_id}/pickup", response_model=OrderRead)
def confirm_pickup(order_id: int, session: Session = Depends(get_session), account: Account = Depends(current_student)):
    """學生自己按「我已取餐」。店家也可以在看板按「已取餐」，誰先按都算數。"""
    order = own_order_or_404(order_id, account, session)
    return order_to_read(session, mark_picked_up(session, order))


@router.post("/orders/{order_id}/feedback", response_model=OrderFeedbackResult, status_code=201)
def give_feedback(
    order_id: int,
    data: OrderFeedbackCreate,
    session: Session = Depends(get_session),
    account: Account = Depends(current_student),
):
    """
    取餐後回饋：實際比預估早（負數）或晚（正數）幾分鐘，0 = 很準；或 skipped=True 表示不回報。
    每張訂單只能回饋或略過一次。數字只拿來校正「預計完成時間」，略過的不加點、不列入校正。
    """
    order = own_order_or_404(order_id, account, session)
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
def get_points(phone: str, session: Session = Depends(get_session), account: Account = Depends(current_account)):
    """查詢自己的點數餘額、可折抵金額、最近 20 筆紀錄（只能查登入帳號的手機）。"""
    phone = own_phone(phone, account)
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
def list_customer_orders(phone: str, session: Session = Depends(get_session), account: Account = Depends(current_account)):
    """「我的訂單」（最近 20 張，新的在前；只能查登入帳號的手機）。"""
    phone = own_phone(phone, account)
    orders = session.exec(
        select(Order).where(Order.phone == phone).order_by(Order.id.desc()).limit(20)
    ).all()
    return [order_to_read(session, o) for o in orders]


# ---------------------------------------------------------------------------
# 首頁：本週人氣榜（頒獎台 / Top 10）
# ---------------------------------------------------------------------------


@router.get("/leaderboard")
def get_leaderboard(
    kind: Literal["food", "drink"] = "food",
    limit: int = Query(default=10, ge=1, le=50),
    session: Session = Depends(get_session),
):
    """🔓 本週人氣榜：本週（週一 12:00 台灣時間起）已做好 / 已取餐訂單裡各品項的份數排名。kind = food / drink。"""
    from app.leaderboard import leaderboard

    return leaderboard(session, kind, limit)
