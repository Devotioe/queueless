"""
models.py —— 定義「資料長什麼樣子」。

SQLModel 的一個 class 可以同時是：
  1. 資料庫的資料表（加上 table=True）
  2. API 請求 / 回應的資料格式（沒加 table=True，就只是資料驗證用的 schema）

資料表：
  Store        店家（類別、位置座標、是否營業、店家自己設定的等待時間）
  QueueReport  學生回報的排隊狀況（本產品的核心！）
  PointEntry   點數紀錄（每筆加點 / 扣點都記一行，加總就是餘額，這種設計叫「帳本 ledger」）
  MenuItem     菜單上的餐點
  Order        預先點餐的訂單（次要功能）
  OrderItem    訂單裡的每一項餐點

TODO（之後的階段）：用學校 Google 帳號登入（@nccu.edu.tw），
     現在先讓學生自己輸入學號字串 student_id，完全沒有驗證，任何人都能冒用。
"""

from datetime import datetime, timezone
from enum import Enum

from sqlmodel import Field, Relationship, SQLModel


def utc_now() -> datetime:
    """取得現在的時間（UTC）。存 UTC 是好習慣，顯示時再換成台灣時間。"""
    return datetime.now(timezone.utc)


class OrderStatus(str, Enum):
    """
    訂單狀態。繼承 str 讓它在 JSON 裡就是普通字串，例如 "pending"。
    流程：pending（已下單）→ preparing（製作中）→ ready（可取餐）→ picked_up（已取餐）
    """

    pending = "pending"
    preparing = "preparing"
    ready = "ready"
    picked_up = "picked_up"


# 每個狀態「下一步」只能是哪個狀態，不能跳步
NEXT_STATUS: dict[OrderStatus, OrderStatus] = {
    OrderStatus.pending: OrderStatus.preparing,
    OrderStatus.preparing: OrderStatus.ready,
    OrderStatus.ready: OrderStatus.picked_up,
}

# 「還在排隊」的狀態：用來計算預購訂單造成的等待
ACTIVE_STATUSES = (OrderStatus.pending, OrderStatus.preparing)


class CrowdLevel(str, Enum):
    """擁擠程度用紅綠燈表示，門檻在 config.py。"""

    green = "green"
    yellow = "yellow"
    red = "red"


# ===========================================================================
# 資料表（table=True）
# ===========================================================================


class Store(SQLModel, table=True):
    # id 是主鍵（primary key）。設成 None 代表「新增時由資料庫自動編號」。
    id: int | None = Field(default=None, primary_key=True)
    name: str
    category: str = Field(index=True)  # 主要類別，例如「便當」「麵」「早午餐」「飲料」
    tags: str = ""  # 其他標籤，用逗號分隔，例如 "便宜,大碗"（簡單起見存成一個字串）
    building: str  # 所在建築，例如「綜院地下室」
    latitude: float | None = None  # 緯度、經度：之後做地圖用
    longitude: float | None = None
    description: str = ""
    is_open: bool = True  # 店家可以暫停營業 / 接單
    avg_prep_minutes: int = 3  # 每張預購訂單大約要做幾分鐘

    # 店家自己在後台設定的「目前大約要等幾分鐘」（None = 沒設定）
    manual_wait_minutes: int | None = None
    manual_wait_updated_at: datetime | None = None

    # Relationship 不是真的欄位，是讓我們可以寫 store.menu_items 直接拿到這家店的菜單
    menu_items: list["MenuItem"] = Relationship(back_populates="store")


class QueueReport(SQLModel, table=True):
    """學生花 10 秒回報：「現在排了幾個人」或「大概還要等幾分鐘」，可以附上號碼牌。"""

    id: int | None = Field(default=None, primary_key=True)
    # foreign_key（外來鍵）：這個值必須是某個 store 的 id
    store_id: int = Field(foreign_key="store.id", index=True)
    student_id: str = Field(index=True)
    queue_length: int | None = None  # 排隊人數
    wait_minutes: int | None = None  # 剩餘等待分鐘
    ticket_number: str | None = None  # 號碼牌（選填）
    points_awarded: int = 0  # 這筆回報拿到幾點（冷卻時間內重複回報 = 0 點）
    created_at: datetime = Field(default_factory=utc_now, index=True)


class PointEntry(SQLModel, table=True):
    """點數帳本：一行就是一次點數變動。餘額 = 所有 delta 加總。"""

    id: int | None = Field(default=None, primary_key=True)
    student_id: str = Field(index=True)
    delta: int  # 正數 = 加點，負數 = 扣點（之後做折抵時用）
    reason: str  # 例如 "queue_report"
    report_id: int | None = Field(default=None, foreign_key="queuereport.id")
    created_at: datetime = Field(default_factory=utc_now)


class MenuItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    store_id: int = Field(foreign_key="store.id", index=True)
    name: str
    price: int  # 新台幣，用整數就好
    is_available: bool = True

    store: Store | None = Relationship(back_populates="menu_items")


class Order(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    store_id: int = Field(foreign_key="store.id", index=True)
    student_id: str  # 取餐時店家喊這個學號 / 名字
    status: OrderStatus = Field(default=OrderStatus.pending, index=True)
    total_price: int = 0
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    items: list["OrderItem"] = Relationship(back_populates="order")


class OrderItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    menu_item_id: int = Field(foreign_key="menuitem.id")
    # 存一份下單當下的名稱和價格，之後店家改價格，舊訂單不會跟著變
    name: str
    unit_price: int
    quantity: int

    order: Order | None = Relationship(back_populates="items")


# ===========================================================================
# API 用的資料格式（沒有 table=True，不會建立資料表）
# ===========================================================================


class StoreRead(SQLModel):
    """學生看到的店家資訊，重點是 estimated_wait_minutes 和 crowd_level。"""

    id: int
    name: str
    category: str
    tags: list[str]
    building: str
    latitude: float | None
    longitude: float | None
    description: str
    is_open: bool
    estimated_wait_minutes: int
    crowd_level: CrowdLevel
    # 等待時間是根據什麼算的："store"（店家設定）/ "reports"（學生回報）/ "orders"（只有預購單）/ "none"（沒資料）
    wait_source: str
    recent_report_count: int  # 最近 30 分鐘有幾筆回報
    pending_order_count: int  # 還沒做好的預購單
    last_report_at: datetime | None


class QueueReportCreate(SQLModel):
    """學生回報時送來的 JSON。queue_length 和 wait_minutes 至少要填一個（在路由裡檢查）。"""

    student_id: str = Field(min_length=1, max_length=30)
    queue_length: int | None = Field(default=None, ge=0, le=300)
    wait_minutes: int | None = Field(default=None, ge=0, le=180)
    ticket_number: str | None = Field(default=None, max_length=20)


class QueueReportRead(SQLModel):
    id: int
    store_id: int
    queue_length: int | None
    wait_minutes: int | None
    ticket_number: str | None
    created_at: datetime
    # 注意：故意不回傳 student_id，別人看不到是誰回報的（隱私）


class QueueReportResult(SQLModel):
    """回報後的回應：這筆回報 + 拿到幾點 + 現在總共幾點。"""

    report: QueueReportRead
    points_awarded: int
    points_balance: int
    message: str


class StoreDetail(StoreRead):
    """店家詳細頁：店家資訊 + 最近的回報。（繼承 StoreRead，欄位全部都有）"""

    recent_reports: list[QueueReportRead]


class PointEntryRead(SQLModel):
    delta: int
    reason: str
    created_at: datetime


class PointsSummary(SQLModel):
    student_id: str
    balance: int
    discount_ntd: int  # 目前點數可以折抵多少錢
    points_per_discount: int
    discount_unit_ntd: int
    history: list[PointEntryRead]


class MenuItemRead(SQLModel):
    id: int
    store_id: int
    name: str
    price: int
    is_available: bool


class OrderItemCreate(SQLModel):
    menu_item_id: int
    quantity: int = Field(default=1, ge=1, le=20)  # ge=大於等於, le=小於等於，自動驗證！


class OrderCreate(SQLModel):
    store_id: int
    student_id: str = Field(min_length=1, max_length=30)
    items: list[OrderItemCreate] = Field(min_length=1)


class OrderItemRead(SQLModel):
    menu_item_id: int
    name: str
    unit_price: int
    quantity: int


class OrderRead(SQLModel):
    id: int
    store_id: int
    store_name: str
    student_id: str
    status: OrderStatus
    total_price: int
    items: list[OrderItemRead]
    created_at: datetime
    updated_at: datetime
    orders_ahead: int  # 前面還有幾張預購單
    estimated_wait_minutes: int


class OrderStatusUpdate(SQLModel):
    status: OrderStatus


class StoreOpenUpdate(SQLModel):
    is_open: bool


class StoreCrowdUpdate(SQLModel):
    """店家手動設定等待時間；傳 null 代表清除（改回用學生回報計算）。"""

    wait_minutes: int | None = Field(default=None, ge=0, le=180)
