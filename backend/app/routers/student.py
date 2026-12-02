"""
routers/student.py —— 學生端會用到的 API。

APIRouter 就像一個「小型的 FastAPI」，我們把相關的 API 放在一起，最後在 main.py 組裝起來。
每個函式上面的 @router.get(...) / @router.post(...) 叫做「裝飾器（decorator）」，
意思是：「當有人用 GET/POST 請求這個網址時，就執行下面這個函式」。

TODO（之後的階段）：改用學校 Google 帳號登入，從登入資訊取得學號，
     而不是相信前端送來的 student_id（現在任何人都能假裝是別人）。
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app import config
from app.database import get_session
from app.models import (
    CrowdLevel,
    MenuItem,
    MenuItemRead,
    Order,
    OrderCreate,
    OrderItem,
    OrderRead,
    PointEntry,
    PointEntryRead,
    PointsSummary,
    QueueReport,
    QueueReportCreate,
    QueueReportRead,
    QueueReportResult,
    Store,
    StoreDetail,
    StoreRead,
)
from app.services import (
    as_utc,
    can_earn_points,
    order_to_read,
    points_balance,
    recent_reports,
    report_to_read,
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
# 店家列表與詳細資訊（核心：排隊前先看哪裡人少）
# ---------------------------------------------------------------------------


@router.get("/stores", response_model=list[StoreRead])
def list_stores(
    # 下面這些都是「網址參數（query parameter）」，例如 /stores?category=麵&max_wait=15
    # 有預設值 None 代表「選填」
    q: str | None = Query(default=None, description="搜尋店名、類別、標籤、建築"),
    category: str | None = None,
    crowd: CrowdLevel | None = Query(default=None, description="只顯示某個顏色"),
    max_wait: int | None = Query(default=None, ge=0, description="最多願意等幾分鐘"),
    open_only: bool = False,
    sort: Literal["wait", "name"] = "wait",
    session: Session = Depends(get_session),
):
    """列出店家，附上預估等待時間和擁擠顏色；可以搜尋、篩選、排序。"""
    stores = session.exec(select(Store).order_by(Store.id)).all()
    results = [store_to_read(session, s) for s in stores]

    # 等待時間是「算出來的」，不是資料庫欄位，所以在 Python 裡篩選（店家不多，這樣很夠用）
    if q:
        keyword = q.strip().lower()
        results = [
            s
            for s in results
            if keyword in f"{s.name} {s.category} {' '.join(s.tags)} {s.building} {s.description}".lower()
        ]
    if category:
        results = [s for s in results if s.category == category]
    if crowd or max_wait is not None:
        # 休息中、或還沒有任何資料的店，等待時間 0 分是假的，不應該出現在「人少 / 等待 ≤ N 分」的結果裡
        results = [s for s in results if s.is_open and s.wait_source != "none"]
    if crowd:
        results = [s for s in results if s.crowd_level == crowd]
    if max_wait is not None:
        results = [s for s in results if s.estimated_wait_minutes <= max_wait]
    if open_only:
        results = [s for s in results if s.is_open]

    if sort == "wait":
        # 營業中的排前面；「尚無資料」的店排在有資料的後面（0 分是沒資料，不是真的不用等）；再依等待時間由短到長
        results.sort(key=lambda s: (not s.is_open, s.wait_source == "none", s.estimated_wait_minutes))
    else:
        results.sort(key=lambda s: s.name)
    return results


@router.get("/categories", response_model=list[str])
def list_categories(session: Session = Depends(get_session)):
    """所有店家類別（給前端的篩選下拉選單用）。"""
    return sorted(set(session.exec(select(Store.category)).all()))


@router.get("/stores/{store_id}", response_model=StoreDetail)
def get_store(store_id: int, session: Session = Depends(get_session)):
    """單一店家的詳細資訊 + 最近的排隊回報。網址裡的 {store_id} 會自動變成函式參數。"""
    return store_to_detail(session, get_store_or_404(store_id, session))


@router.get("/stores/{store_id}/menu", response_model=list[MenuItemRead])
def get_menu(store_id: int, session: Session = Depends(get_session)):
    """某家店的菜單。"""
    get_store_or_404(store_id, session)
    statement = select(MenuItem).where(MenuItem.store_id == store_id).order_by(MenuItem.id)
    return session.exec(statement).all()


# ---------------------------------------------------------------------------
# 群眾回報 + 點數
# ---------------------------------------------------------------------------


@router.get("/stores/{store_id}/reports", response_model=list[QueueReportRead])
def list_reports(store_id: int, session: Session = Depends(get_session)):
    """最近 30 分鐘內的排隊回報（新的在前）。"""
    get_store_or_404(store_id, session)
    return [report_to_read(r) for r in recent_reports(session, store_id)]


@router.post("/stores/{store_id}/reports", response_model=QueueReportResult, status_code=201)
def create_report(store_id: int, data: QueueReportCreate, session: Session = Depends(get_session)):
    """
    學生回報排隊狀況。

    參數 data 的型別是 QueueReportCreate，FastAPI 會自動：
      1. 把請求的 JSON 轉成 QueueReportCreate 物件
      2. 檢查格式（例如 wait_minutes 要在 0~180 之間）
      3. 格式錯誤就自動回 422 錯誤，我們完全不用自己寫這些檢查！
    """
    get_store_or_404(store_id, session)
    if data.queue_length is None and data.wait_minutes is None:
        raise HTTPException(status_code=422, detail="請至少填寫排隊人數或等待分鐘其中一個")

    student_id = data.student_id.strip()
    if not student_id:
        raise HTTPException(status_code=422, detail="請先輸入學號")
    # 冷卻時間內重複回報：回報還是會被記錄（資料越多越準），只是不給點數
    award = config.POINTS_PER_REPORT if can_earn_points(session, student_id, store_id) else 0

    report = QueueReport(
        store_id=store_id,
        student_id=student_id,
        queue_length=data.queue_length,
        wait_minutes=data.wait_minutes,
        ticket_number=(data.ticket_number or "").strip() or None,
        points_awarded=award,
    )
    session.add(report)
    session.flush()  # flush = 先送到資料庫拿到 report.id，但還沒正式 commit

    if award:
        session.add(PointEntry(student_id=student_id, delta=award, reason="queue_report", report_id=report.id))
    session.commit()  # 回報和點數「一起」寫入，要嘛都成功、要嘛都失敗（交易 transaction）
    session.refresh(report)

    message = (
        f"感謝回報！獲得 {award} 點"
        if award
        else f"感謝回報！同一家店 {config.REPORT_COOLDOWN_MINUTES} 分鐘內只能拿一次點數"
    )
    return QueueReportResult(
        report=report_to_read(report),
        points_awarded=award,
        points_balance=points_balance(session, student_id),
        message=message,
    )


@router.get("/students/{student_id}/points", response_model=PointsSummary)
def get_points(student_id: str, session: Session = Depends(get_session)):
    """查詢學生的點數餘額、可折抵金額、最近 20 筆紀錄。"""
    balance = points_balance(session, student_id)
    entries = session.exec(
        select(PointEntry)
        .where(PointEntry.student_id == student_id)
        .order_by(PointEntry.id.desc())
        .limit(20)
    ).all()
    return PointsSummary(
        student_id=student_id,
        balance=balance,
        # // 是「整數除法」：例如 32 // 15 = 2，代表可以換 2 次折抵
        discount_ntd=(balance // config.POINTS_PER_DISCOUNT) * config.DISCOUNT_NTD,
        points_per_discount=config.POINTS_PER_DISCOUNT,
        discount_unit_ntd=config.DISCOUNT_NTD,
        history=[PointEntryRead(delta=e.delta, reason=e.reason, created_at=as_utc(e.created_at)) for e in entries],
    )


# ---------------------------------------------------------------------------
# 預購（次要功能）
# ---------------------------------------------------------------------------


@router.post("/orders", response_model=OrderRead, status_code=201)
def create_order(data: OrderCreate, session: Session = Depends(get_session)):
    """學生預先點餐。"""
    store = get_store_or_404(data.store_id, session)
    if not store.is_open:
        # 409 Conflict：請求本身沒錯，但目前的狀態不允許（店家暫停接單）
        raise HTTPException(status_code=409, detail="這家店目前暫停接單")

    if not data.student_id.strip():
        raise HTTPException(status_code=422, detail="請先輸入學號")
    order = Order(store_id=store.id, student_id=data.student_id.strip())
    total = 0
    for line in data.items:
        menu_item = session.get(MenuItem, line.menu_item_id)
        # 確認這道菜存在、而且真的是這家店的菜（不能在 A 店點 B 店的菜）
        if menu_item is None or menu_item.store_id != store.id:
            raise HTTPException(status_code=400, detail=f"餐點 {line.menu_item_id} 不屬於這家店")
        if not menu_item.is_available:
            raise HTTPException(status_code=409, detail=f"「{menu_item.name}」已經賣完了")
        order.items.append(
            OrderItem(menu_item_id=menu_item.id, name=menu_item.name, unit_price=menu_item.price, quantity=line.quantity)
        )
        total += menu_item.price * line.quantity
    order.total_price = total

    session.add(order)  # 告訴 Session：這筆資料要存進去（連同 order.items 一起）
    session.commit()  # 真的寫進資料庫
    session.refresh(order)  # 重新讀取，拿到資料庫自動產生的 id
    return order_to_read(session, order)


@router.get("/orders/{order_id}", response_model=OrderRead)
def get_order(order_id: int, session: Session = Depends(get_session)):
    """查詢訂單狀態。前端每隔幾秒呼叫一次（polling），看看做好了沒。"""
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="找不到這張訂單")
    return order_to_read(session, order)
