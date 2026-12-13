"""
models.py —— 定義「資料長什麼樣子」。

SQLModel 的一個 class 可以同時是：
  1. 資料庫的資料表（加上 table=True）
  2. API 請求 / 回應的資料格式（沒加 table=True，就只是資料驗證用的 schema）

資料表：
  Store        店家（類別、位置座標、是否接單、每單製作分鐘）
  MenuItem     菜單上的餐點
  Order        訂單（線上預購 online + 現場櫃台 counter，共用同一組取餐號碼）← 本產品的核心！
  OrderItem    訂單裡的每一項餐點
  OrderFeedback 取餐後的「準不準」回饋：實際比預估早 / 晚幾分鐘（每張訂單一次）
  PointEntry   點數紀錄（每筆加點 / 扣點都記一行，加總就是餘額，這種設計叫「帳本 ledger」）

【新設計】像麥當勞一樣，所有點餐都進系統：每家店每天的取餐號碼從 1 開始，
線上和現場的訂單排在同一個佇列裡。等待時間和紅綠燈「只看這個號碼佇列」。
學生取餐後可以回饋「比預估早 / 晚幾分鐘」，這只拿來校正個別訂單的預計完成時間、
並在店家端顯示準確度，不會影響紅綠燈。

  Account      登入帳號（學生 / 店家 / 管理員），密碼只存雜湊
  AuthSession  登入 token（只存 SHA-256）

登入：學生用手機 + 密碼，店家和管理員用帳號名稱 + 密碼（見 app/auth.py）。
學生帳號的手機就是訂單和點數的鍵，所以舊的「手機 → 訂單 / 點數」關聯完全不變。
"""

from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from app import clock



def utc_now() -> datetime:
    """取得現在的時間（UTC）。存 UTC 是好習慣，顯示時再換成台灣時間。
    走 app.clock：平常就是系統時間，demo 時可以用 QUEUELESS_FAKE_NOW 假裝現在是別的時間。"""
    return clock.now()


class OrderStatus(str, Enum):
    """
    訂單狀態。繼承 str 讓它在 JSON 裡就是普通字串，例如 "pending"。
    流程：pending（已下單）→ preparing（製作中）→ ready（可取餐）→ picked_up（已取餐）
    """

    pending = "pending"
    preparing = "preparing"
    ready = "ready"
    picked_up = "picked_up"


class OrderSource(str, Enum):
    """訂單從哪裡來：online = 學生用手機預購；counter = 店家在櫃台幫現場客人點。"""

    online = "online"
    counter = "counter"


# 每個狀態「下一步」只能是哪個狀態，不能跳步
NEXT_STATUS: dict[OrderStatus, OrderStatus] = {
    OrderStatus.pending: OrderStatus.preparing,
    OrderStatus.preparing: OrderStatus.ready,
    OrderStatus.ready: OrderStatus.picked_up,
}

# 「還沒做好」的狀態：這些訂單決定了等待時間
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
    is_open: bool = True  # 店家可以暫停接單（線上和櫃台都不能下單）。這是「臨時休息」開關，跟營業時間是兩件事：要同時「沒暫停」且「在營業時間內」才能下單
    # 每週營業時間（JSON 字串，格式見 app/hours.py）。None / 空 = 沒有資料 → 不限制點餐
    opening_hours: str | None = None
    hours_verified: bool = False  # True = 有官方 / 店家 / 可靠來源可以對照；False = 估計值（demo 用）
    hours_source: str = ""  # 來源說明（網址或「估計」的理由）
    hours_note: str = ""  # 備註，例如「寒暑假另行公告」
    # 管理員可以把店家「隱藏」：學生端的列表、地圖、推薦都看不到（例如還在準備、或已歇業）
    is_hidden: bool = False
    # 舊的店家「每單分鐘」設定：已不再使用（等待時間改用品項製餐時間），保留欄位避免改舊資料庫
    avg_prep_minutes: int = 3
    # Google 地圖星等快照（種子資料寫入，見 seed.py GOOGLE_RATINGS）。None = 沒有資料，學生端不顯示
    rating: float | None = None  # 1～5，小數 1 位
    rating_count: int | None = None  # 評論數
    ratings_as_of: str | None = None  # 快照日期，例如 "2026-12-12"

    # Relationship 不是真的欄位，是讓我們可以寫 store.menu_items 直接拿到這家店的菜單
    menu_items: list["MenuItem"] = Relationship(back_populates="store")


class MenuItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    store_id: int = Field(foreign_key="store.id", index=True)
    name: str
    price: int  # 新台幣，用整數就好
    is_available: bool = True
    # 單位成本（新台幣）：店家自己設定，只在店家端 / 報表使用；學生端 API 不會回傳。None = 還沒設定
    unit_cost: int | None = None
    # 預設製餐時間（分鐘）：店家自己設定，作為「這一單要做幾分鐘」的預估依據。None = 還沒設定 → 用店家的每單分鐘
    default_prep_minutes: int | None = None

    store: Store | None = Relationship(back_populates="menu_items")


class Order(SQLModel, table=True):
    # 同一家店、同一天，取餐號碼不能重複
    __table_args__ = (UniqueConstraint("store_id", "business_date", "pickup_number"),)

    id: int | None = Field(default=None, primary_key=True)
    store_id: int = Field(foreign_key="store.id", index=True)
    source: OrderSource = Field(default=OrderSource.online, index=True)
    business_date: str = Field(index=True)  # 營業日（台灣時間），例如 "2026-12-02"
    pickup_number: int  # 取餐號碼：每家店每天從 1 開始
    # 姓名、手機：線上預購必填；櫃台點餐兩者都選填（有填手機才能累積點數）
    customer_name: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, index=True, max_length=20)  # 存成 09xxxxxxxx
    status: OrderStatus = Field(default=OrderStatus.pending, index=True)
    total_price: int = 0
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    # 每個狀態的時間點：用來算「實際製作花了幾分鐘」
    started_at: datetime | None = None  # 開始製作
    ready_at: datetime | None = None  # 做好了（叫號）
    picked_up_at: datetime | None = None  # 已取餐
    # 下單當下系統給的預估（之後學生回饋「早 / 晚幾分鐘」就是跟這個比）
    initial_wait_minutes: int = 0
    initial_estimated_ready_at: datetime | None = None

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


class OrderFeedback(SQLModel, table=True):
    """
    取餐後的回饋：實際拿到餐點的時間，比下單時的預估「早或晚幾分鐘」。
    delta_minutes < 0 = 比預估早；0 = 很準；> 0 = 比預估晚。每張訂單只能回饋或略過一次。
    skipped=True 表示學生按「不回報」：不加點、不列入 ETA 校正。
    （這就是 README「建議」第 1 點：不問排隊人數，改問「預估準不準」）
    """

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id", unique=True)
    store_id: int = Field(foreign_key="store.id", index=True)
    # 略過回報時仍存 0，但校正與統計只看 skipped=False 的列，避免把它當成「準時」
    delta_minutes: int = 0
    skipped: bool = False
    points_awarded: int = 0
    created_at: datetime = Field(default_factory=utc_now, index=True)


class Role(str, Enum):
    """帳號角色：student 學生（用手機登入）、store 店家（綁一家店）、admin 管理員。"""

    student = "student"
    store = "store"
    admin = "admin"


class Account(SQLModel, table=True):
    """
    登入帳號。學生的 login 是手機號碼（09xxxxxxxx，同時也是訂單 / 點數的識別），
    店家和管理員的 login 是帳號名稱（小寫英數）。密碼只存雜湊（PBKDF2-SHA256 + 隨機 salt），絕不存明碼。
    """

    id: int | None = Field(default=None, primary_key=True)
    role: Role = Field(default=Role.student, index=True)
    login: str = Field(unique=True, index=True, max_length=40)
    display_name: str = Field(max_length=30)
    password_hash: str
    store_id: int | None = Field(default=None, foreign_key="store.id", index=True)  # 只有店家帳號有
    is_active: bool = True
    created_at: datetime = Field(default_factory=utc_now)
    # 政大 Google 登入：第一次用 Google 登入時建立 / 之後綁定。google_sub 是 Google 帳號的永久識別碼。
    # 只用 Google 登入、還沒設手機的學生，login 是系統產生的 "google-xxxx"（不是手機）；設好手機後 login 會換成手機。
    email: str | None = Field(default=None, unique=True, index=True, max_length=120)
    google_sub: str | None = Field(default=None, unique=True, index=True, max_length=64)


class AuthSession(SQLModel, table=True):
    """登入工作階段：登入成功發一個隨機 token 給前端；資料庫只存 token 的 SHA-256，不存 token 本身。"""

    id: int | None = Field(default=None, primary_key=True)
    token_hash: str = Field(unique=True, index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    created_at: datetime = Field(default_factory=utc_now)
    expires_at: datetime


class StudentPreference(SQLModel, table=True):
    """
    學生的口味偏好（註冊後的小問卷 / 人像頁「口味偏好」）。一個學生帳號最多一列。
    多選的欄位（categories、diet）用逗號存成一個字串，跟 Store.tags 一樣簡單。
    所有欄位都可以留空（= 沒填就不影響推薦）。
    """

    id: int | None = Field(default=None, primary_key=True)
    account_id: int = Field(foreign_key="account.id", unique=True, index=True)
    categories: str = ""  # 喜歡的店家類別（逗號分隔），例如 "麵,便當"
    budget: str | None = None  # 一餐預算區間：under80 / 80_120 / 120_180 / over180
    walk_minutes: int | None = None  # 願意走多久：5 / 10 / 15（15 = 15 分鐘以上）
    diet: str = ""  # 飲食限制（逗號分隔）：no_spicy / vegetarian / no_beef / no_seafood
    updated_at: datetime = Field(default_factory=utc_now)


class PointEntry(SQLModel, table=True):
    """點數帳本：一行就是一次點數變動。餘額 = 所有 delta 加總。"""

    id: int | None = Field(default=None, primary_key=True)
    phone: str = Field(index=True)  # 用手機號碼當點數帳本的鍵
    delta: int  # 正數 = 加點，負數 = 扣點（之後做折抵時用）
    reason: str  # 例如 "order_completed"
    order_id: int | None = Field(default=None, foreign_key="order.id")
    created_at: datetime = Field(default_factory=utc_now)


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
    # 系統預估等待 = 還沒做好的每一張單 Σ（品項預設製餐時間 × 份數），製作中的扣掉已做時間
    estimated_wait_minutes: int
    # 過去實際平均 = 同樣的加總，但用品項近 30 天實際平均出餐時間
    actual_avg_wait_minutes: int
    # 過去平均：這家店近 30 天已完成訂單「下單 → 做好」實際花的平均分鐘（四捨五入）；資料不足（少於 3 張）= None
    past_avg_wait_min: int | None = None
    crowd_level: CrowdLevel
    active_order_count: int  # 還沒做好的訂單（已下單 + 製作中），線上 + 櫃台
    # Google 地圖星等快照（不是即時資料）；None = 沒有資料
    rating: float | None = None
    rating_count: int | None = None
    ratings_as_of: str | None = None
    # ---- 營業時間（伺服器用台灣時間算好；前端只負責顯示）----
    # is_open 是店家的「臨時暫停」開關；open_now 才是「現在真的能點餐」（沒暫停 + 在營業時間內）
    open_now: bool = True
    closed_reason: str | None = None  # None = 營業中；"paused" 店家暫停接單；"hours" 不在營業時間
    has_hours: bool = False  # 有沒有營業時間資料（沒有 = 不限制）
    opening_hours: dict[str, list[list[str]]] | None = None  # 每週營業時間（mon..sun → [[開始, 結束], ...]）
    today_ranges: list[list[str]] = []  # 今天的營業時間段；公休 = []
    closes_at: datetime | None = None  # 營業中：這一段幾點打烊（UTC，前端轉成當地時間）
    next_open_at: datetime | None = None  # 休息中：下次開門（UTC）
    hours_verified: bool = False
    hours_source: str = ""
    hours_note: str = ""
    server_now: datetime | None = None  # 伺服器現在的時間（可能是 demo 假時間），前端用它而不是手機時間


class FeedbackStats(SQLModel):
    """店家端看的「預估準不準」統計（只用來校正預計完成時間，不影響紅綠燈）。"""

    count: int  # 最近幾筆回饋
    average_delta_minutes: float | None  # 平均：負 = 通常比預估早，正 = 通常比預估晚
    within_2_minutes_pct: int | None  # 誤差在 ±2 分鐘內的比例（%）
    earlier_count: int
    on_time_count: int
    later_count: int
    eta_adjust_minutes: int  # 目前套用在「預計完成時間」上的校正分鐘


class StoreAdmin(StoreRead):
    """店家端看到的店家資訊：多了回饋統計。"""

    feedback: FeedbackStats


class StoreDetail(StoreRead):
    """店家詳細頁：店家資訊 + 現在叫到的號碼。"""

    now_calling: list[int]  # 可取餐（ready）的號碼
    preparing_numbers: list[int]  # 已下單 / 製作中的號碼（照順序）


class CallingBoard(SQLModel):
    """叫號螢幕用：製作中的號碼、請取餐的號碼。"""

    store_id: int
    store_name: str
    is_open: bool
    preparing_numbers: list[int]
    ready_numbers: list[int]
    estimated_wait_minutes: int  # 系統預估
    actual_avg_wait_minutes: int  # 過去實際平均
    crowd_level: CrowdLevel


class PointEntryRead(SQLModel):
    delta: int
    reason: str
    created_at: datetime


class PointsSummary(SQLModel):
    phone: str
    phone_masked: str
    balance: int
    discount_ntd: int  # 目前點數可以折抵多少錢
    points_per_discount: int
    discount_unit_ntd: int
    points_per_order: int
    history: list[PointEntryRead]


class MenuItemRead(SQLModel):
    """學生端看到的菜單：刻意不含成本。"""

    id: int
    store_id: int
    name: str
    price: int
    is_available: bool


class MenuItemAdmin(MenuItemRead):
    """店家端看到的菜單：多了單位成本、預設製餐時間，以及近 30 天實際平均出餐時間（None = 未設定 / 沒有資料）。"""

    unit_cost: int | None
    default_prep_minutes: int | None = None
    avg_prep_minutes_30d: float | None = None  # 近 30 天實際平均（接單開始製作 → 做好了），一位小數
    prep_sample_count: int = 0  # 平均用了幾張訂單


class MenuItemPrepUpdate(SQLModel):
    """店家設定某個品項的預設製餐時間（分鐘）；None 表示清除（未設定 → 預估改用店家的每單分鐘）。"""

    default_prep_minutes: int | None = Field(default=None, ge=1, le=120)


class MenuItemCostUpdate(SQLModel):
    """店家設定某個品項的單位成本；unit_cost=None 表示清除（未設定）。"""

    unit_cost: int | None = Field(default=None, ge=0, le=100000)


class ReportTotals(SQLModel):
    order_count: int
    revenue: int  # 營收（所有已取餐訂單）
    cost: int  # 成本（只算「有設定成本」的品項）
    profit: int  # 盈餘 = 有設定成本的品項營收 − 成本
    margin_pct: float | None  # 毛利率 = 盈餘 ÷ 有設定成本的品項營收；沒有任何成本資料時是 None
    costed_revenue: int  # 有設定成本的品項營收
    uncosted_revenue: int  # 還沒設定成本的品項營收（不列入盈餘）


class ReportItem(SQLModel):
    menu_item_id: int
    name: str
    quantity: int
    revenue: int
    unit_cost: int | None
    cost: int | None  # 未設定成本 = None
    profit: int | None


class ReportPoint(SQLModel):
    label: str  # 今天 = 小時 "08"；本月 = 日 "07"；本年 = 月 "03"
    orders: int
    revenue: int
    profit: int  # 只含有設定成本的品項


class StoreReport(SQLModel):
    store_id: int
    period: str  # day / month / year
    date: str  # 對應 period 的 YYYY-MM-DD / YYYY-MM / YYYY
    start_date: str
    end_date: str
    totals: ReportTotals
    items: list[ReportItem]
    series: list[ReportPoint]
    uncosted_item_count: int  # 這段期間有賣、但沒設定成本的品項數


class OrderItemCreate(SQLModel):
    menu_item_id: int
    quantity: int = Field(default=1, ge=1, le=20)  # ge=大於等於, le=小於等於，自動驗證！


class OrderCreate(SQLModel):
    """學生線上預購：要先登入，姓名和手機直接用登入帳號的（手機是點數和「我的訂單」的識別）。
    name / phone 欄位保留只是為了相容舊前端，後端會忽略。"""

    store_id: int
    name: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=20)
    items: list[OrderItemCreate] = Field(min_length=1)


class CounterOrderCreate(SQLModel):
    """店家櫃台幫現場客人點餐：姓名和手機都選填（有填手機才能集點）。"""

    name: str | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=20)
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
    source: OrderSource
    pickup_number: int
    business_date: str
    customer_name: str | None
    phone_masked: str | None  # 店家看板用，例如 0912-***-678；沒留手機就是 None
    has_phone: bool  # 有沒有留手機（有的話取餐會加點）
    status: OrderStatus
    total_price: int
    items: list[OrderItemRead]
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    ready_at: datetime | None
    picked_up_at: datetime | None
    orders_ahead: int  # 前面還有幾張還沒做好的訂單（線上 + 櫃台）
    estimated_wait_minutes: int  # 系統預估：大約再幾分鐘做好
    actual_avg_wait_minutes: int  # 過去實際平均：同樣算法但用品項近 30 天實際平均
    estimated_ready_at: datetime | None  # 預計幾點做好（已做好就是 None）
    initial_wait_minutes: int  # 下單當下的預估分鐘
    initial_estimated_ready_at: datetime | None
    points_awarded: int  # 這張訂單拿到的點數（取餐完成 + 回饋）
    feedback_delta_minutes: int | None  # 學生回饋：比預估早（負）/ 晚（正）幾分鐘；略過或還沒回饋是 None
    feedback_skipped: bool  # 學生按了「不回報」
    can_give_feedback: bool  # 已取餐、還沒回饋也還沒略過 → 可以回饋
    can_confirm_pickup: bool  # 可取餐 → 學生或店家都能按「我已取餐 / 已取餐」


class OrderFeedbackCreate(SQLModel):
    """學生回饋：比預估早（負數）或晚（正數）幾分鐘，0 = 很準；skipped=True 表示不回報。"""

    skipped: bool = False
    delta_minutes: int | None = Field(default=None, ge=-60, le=60)


class OrderFeedbackResult(SQLModel):
    order: "OrderRead"
    points_awarded: int
    points_balance: int | None
    message: str


class OrderStatusUpdate(SQLModel):
    status: OrderStatus


class StoreOpenUpdate(SQLModel):
    is_open: bool


class StoreHoursUpdate(SQLModel):
    """店家設定自己的每週營業時間：{mon: [["11:00","14:00"],["17:00","20:00"]], ..., sun: []}。
    少寫的星期當作公休；傳 null 表示清除（= 不限制點餐）。"""

    opening_hours: dict[str, list[list[str]]] | None = None
    hours_note: str | None = Field(default=None, max_length=100)


# ===========================================================================
# 帳號 / 登入
# ===========================================================================


class AccountRead(SQLModel):
    id: int
    role: Role
    login: str
    display_name: str
    phone: str | None  # 學生帳號 = login（手機）；其他角色是 None；Google 登入還沒設手機的學生也是 None
    email: str | None = None  # 綁定的政大 Google email
    google_linked: bool = False
    has_password: bool = True  # False = 只用 Google 登入的帳號，還沒設密碼
    store_id: int | None
    store_name: str | None
    is_active: bool
    created_at: datetime


class RegisterRequest(SQLModel):
    """學生自己註冊：手機 + 姓名 + 密碼。"""

    phone: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=128)


class LoginRequest(SQLModel):
    """login = 學生的手機，或店家 / 管理員的帳號名稱。
    portal = 從哪個前端登入（student / store / admin），用來擋掉「店家帳號登入學生端」這種情況。"""

    login: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)
    portal: Role | None = None


class LoginResult(SQLModel):
    token: str
    expires_at: datetime
    account: AccountRead


class GoogleCredential(SQLModel):
    """前端 Google Identity Services 拿到的 ID token（JWT）。"""

    credential: str = Field(min_length=1, max_length=4096)


class GoogleLoginResult(LoginResult):
    is_new: bool = False  # 這次是第一次用 Google 登入（剛建立帳號）→ 前端接著問手機、再跑問卷
    needs_phone: bool = False  # 帳號還沒有手機（訂單和點數要靠手機）


class GoogleConfig(SQLModel):
    enabled: bool
    client_id: str | None = None
    allowed_domains: list[str] = []


class PhoneSet(SQLModel):
    phone: str = Field(min_length=1, max_length=20)


class PasswordChange(SQLModel):
    old_password: str = Field(default="", max_length=128)  # 只用 Google 登入、還沒設過密碼的帳號可以留空
    new_password: str = Field(min_length=1, max_length=128)


# ---- 管理端 ----


class AdminStoreRead(StoreRead):
    is_hidden: bool
    menu_item_count: int
    today_order_count: int
    account_count: int  # 綁這家店的店家帳號數


class AdminStoreWrite(SQLModel):
    """新增 / 修改店家：PATCH 時只送要改的欄位。"""

    name: str | None = Field(default=None, min_length=1, max_length=40)
    category: str | None = Field(default=None, min_length=1, max_length=20)
    tags: list[str] | None = None
    building: str | None = Field(default=None, max_length=40)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str | None = Field(default=None, max_length=200)
    is_open: bool | None = None
    is_hidden: bool | None = None


class AdminAccountCreate(SQLModel):
    role: Role
    login: str = Field(min_length=1, max_length=40)
    display_name: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=128)
    store_id: int | None = None


class AdminAccountUpdate(SQLModel):
    role: Role | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=30)
    store_id: int | None = None
    is_active: bool | None = None


class PasswordReset(SQLModel):
    new_password: str = Field(min_length=1, max_length=128)


class TopStore(SQLModel):
    store_id: int
    name: str
    orders: int


class AdminOverview(SQLModel):
    business_date: str
    today_orders: int
    today_online_orders: int
    active_orders: int  # 還沒取餐（已下單 / 製作中 / 可取餐）
    stores_total: int
    stores_open: int
    stores_hidden: int
    students_registered: int
    store_accounts: int
    top_stores: list[TopStore]  # 今天訂單數前 5 名


class PreferenceWrite(SQLModel):
    """PUT /preferences 的內容。全部選填；送空的就等於「什麼都不偏好」。"""

    categories: list[str] = Field(default_factory=list, max_length=12)
    budget: str | None = None
    walk_minutes: int | None = None
    diet: list[str] = Field(default_factory=list, max_length=8)


class PreferenceRead(SQLModel):
    is_set: bool  # 有沒有填過（沒填過 = 推薦完全照冷啟動 / 點餐紀錄）
    categories: list[str]
    budget: str | None
    walk_minutes: int | None
    diet: list[str]
    updated_at: datetime | None
