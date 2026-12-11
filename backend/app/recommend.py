"""
recommend.py —— 「為你推薦」：規則式加權打分（不是 AI 模型，也沒有呼叫任何 LLM）。

這支程式只做一件事：給定「學生是誰（手機）」、「現在幾點」、「人在哪」，
把每家開著的店打分數，分成幾排推薦。每個分數都介於 0～1，最後用權重加起來，所以可以在課堂上逐項解釋。

═══════════════ 打分公式 ═══════════════

【四個基本訊號，全部 0～1】
  wait  等待分數   = max(0, 1 − 系統預估分鐘 / 30)            0 分鐘 = 1，30 分鐘以上 = 0
  dist  距離分數   = max(0, 1 − 距離公里 / 1.2)               貼身 = 1，1.2 公里以上 = 0
                     （有定位用你的位置；沒有就用「政大正門」當參考點）
  time  時段分數   = 符合現在時段 1.0 ／ 普通 0.5 ／ 不合時段 0.15
                     早上(5–10)→早午餐 · 下午(14–16)→飲料 · 晚上(21–4)→宵夜 · 其他時段普通
  taste 口味分數   = 0.6 × 你點過這個類別的比例 + 0.4 × 這家有你常點的品項（0 或 1）
  pop   人氣分數   = log(1 + 近 30 天取餐單數) / log(1 + 全店最多)  （只在沒有點餐紀錄時用）
  price 價位吻合   = max(0, 1 − |ln(這家菜單中位價 / 你平均點的單價)| / ln 2.5)

【第 1 排 現在不用等】只收開著、綠燈（< 10 分）的店
  有點餐紀錄：0.45·wait + 0.20·dist + 0.15·time + 0.20·taste
  沒有紀錄：  0.45·wait + 0.20·dist + 0.15·time + 0.20·pop      ← 冷啟動：人氣 + 不用等

【第 2 排 跟你常吃的很像】（要有點餐紀錄）用來分流人潮
  找出你常吃的店 L（最多 3 家）。對每家開著的店 S ≠ L：
  相似度 sim(L,S) = 0.4·同類別 + 0.4·標籤重疊（Jaccard）+ 0.2·S 的菜單有你常點的品項；至少 0.3 才算「很像」
  分數 = 0.40·sim·常客權重 + 0.30·wait + 0.15·dist + 0.10·time + 分流加分 0.25
  分流加分：L 現在 ≥ 15 分（黃燈以上），而 S 比 L 至少快 8 分鐘，而且 S 本身 ≤ 15 分。
  → 理由會寫成「阿關麵店現在要 28 分，大隻佬也有牛肉麵，只要 8 分」。
  如果你常吃的店休息中，同樣找相似的店替代。

【第 3 排 換換口味】（要有點餐紀錄）你還沒點過的類別，每個類別只推一家，等待 ≤ 15 分
  分數 = 0.40·wait + 0.20·dist + 0.20·time + 0.20·price

【冷啟動（沒有點餐紀錄）】只出兩排：現在不用等、大家常點（0.50·pop + 0.30·wait + 0.20·dist，等待 ≤ 15 分）。
  前端會溫和地說「你還沒有點餐紀錄，先推薦大家常點、現在又不用等的店」。

休息中的店一律不推薦（除了在「很像」那排當作「替代對象」的說明）。
理由用代碼 + 參數回傳（reason.code / reason.params），由前端依語言翻成中文或英文。
"""

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlmodel import Session, SQLModel, select

from app.models import MenuItem, Order, OrderItem, OrderStatus, Store, StoreRead, utc_now
from app.services import BUSINESS_TZ, as_utc, store_to_read

# 政大正門（約略）：沒有定位時當作距離的參考點
NCCU_GATE = (24.98770, 121.57590)

WAIT_SCALE_MIN = 30.0  # wait 分數：30 分鐘以上 = 0
DIST_SCALE_KM = 1.2  # dist 分數：1.2 公里以上 = 0
NO_WAIT_MAX_MIN = 10  # 「不用等」= 綠燈（config.GREEN_MAX_MINUTES）
BUSY_MIN = 15  # 常吃的店 ≥ 15 分算「忙」
SWAP_GAIN_MIN = 8  # 替代店至少快這麼多分鐘才算「分流」
SWAP_MAX_WAIT = 15  # 替代店本身也不能太久
SIMILAR_MIN = 0.3
NEW_TASTE_MAX_WAIT = 15
POPULAR_MAX_WAIT = 15
ROW_LIMIT = 5

# 早午餐 / 宵夜 / 飲料 的判斷用字（比對類別、標籤、店名）
BREAKFAST_WORDS = ("早午餐", "早餐", "蛋餅", "吐司", "漢堡")
LATE_WORDS = ("宵夜", "炸雞", "炸物")
DRINK_WORDS = ("飲料", "手搖", "茶飲")


# ---------------------------------------------------------------------------
# 回傳格式
# ---------------------------------------------------------------------------


class Reason(SQLModel):
    code: str  # no_wait / popular / similar_swap / similar / similar_closed / try_new
    params: dict[str, str | int | float] = {}


class RecItem(SQLModel):
    store: StoreRead
    distance_m: int
    score: float
    reason: Reason


class RecRow(SQLModel):
    key: str  # no_wait / popular / similar / try_new
    items: list[RecItem]


class RecProfile(SQLModel):
    order_count: int
    top_stores: list[str]
    top_categories: list[str]
    top_items: list[str]
    avg_unit_price: int | None


class Recommendations(SQLModel):
    cold_start: bool
    meal: str  # morning / lunch / afternoon / dinner / late
    hour: int
    reference: str  # user / nccu_gate
    profile: RecProfile
    rows: list[RecRow]


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def meal_of_hour(hour: int) -> str:
    if 5 <= hour <= 10:
        return "morning"
    if 11 <= hour <= 13:
        return "lunch"
    if 14 <= hour <= 16:
        return "afternoon"
    if 17 <= hour <= 20:
        return "dinner"
    return "late"


def store_words(store: StoreRead) -> str:
    return f"{store.name} {store.category} {' '.join(store.tags)}"


def time_score(store: StoreRead, meal: str) -> float:
    words = store_words(store)
    breakfast = any(w in words for w in BREAKFAST_WORDS)
    late = any(w in words for w in LATE_WORDS)
    drink = any(w in words for w in DRINK_WORDS)
    if meal == "morning":
        return 1.0 if breakfast else (0.15 if late else 0.5)
    if meal == "afternoon":
        return 1.0 if drink else 0.5
    if meal == "late":
        if late:
            return 1.0
        return 0.15 if breakfast else 0.5
    if meal == "dinner":
        return 0.3 if breakfast and not late else 0.5
    return 0.3 if (late and not breakfast) else 0.5  # lunch：宵夜店普通偏低


def wait_score(minutes: int) -> float:
    return max(0.0, 1.0 - minutes / WAIT_SCALE_MIN)


def dist_score(km: float) -> float:
    return max(0.0, 1.0 - km / DIST_SCALE_KM)


def store_keywords(store: StoreRead) -> set[str]:
    return {store.category, *store.tags}


def store_similarity(a: StoreRead, b: StoreRead, item_hit: bool) -> float:
    ka, kb = store_keywords(a), store_keywords(b)
    jaccard = len(ka & kb) / len(ka | kb) if ka | kb else 0.0
    return 0.4 * (a.category == b.category) + 0.4 * jaccard + 0.2 * item_hit


def median(values: list[int]) -> float | None:
    if not values:
        return None
    vals = sorted(values)
    mid = len(vals) // 2
    return float(vals[mid]) if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def item_matches(favorite: str, menu_name: str) -> bool:
    """品項名稱互相包含就算同一種（「牛肉麵」≈「紅燒牛肉麵」）。"""
    return len(favorite) >= 2 and len(menu_name) >= 2 and (favorite in menu_name or menu_name in favorite)


# ---------------------------------------------------------------------------
# 學生的口味檔案（從點餐紀錄來）
# ---------------------------------------------------------------------------


class Profile:
    def __init__(self, session: Session, phone: str | None, stores: dict[int, StoreRead]):
        self.store_counts: Counter[int] = Counter()
        self.category_counts: Counter[str] = Counter()
        self.item_counts: Counter[str] = Counter()
        self.order_count = 0
        spent = qty = 0
        if phone:
            orders = session.exec(select(Order).where(Order.phone == phone)).all()
            self.order_count = len(orders)
            for o in orders:
                self.store_counts[o.store_id] += 1
                if o.store_id in stores:
                    self.category_counts[stores[o.store_id].category] += 1
            if orders:
                rows = session.exec(select(OrderItem).where(OrderItem.order_id.in_([o.id for o in orders]))).all()
                for r in rows:
                    self.item_counts[r.name] += r.quantity
                    spent += r.unit_price * r.quantity
                    qty += r.quantity
        self.avg_unit_price = round(spent / qty) if qty else None

    @property
    def cold(self) -> bool:
        return self.order_count == 0

    def top_items(self, n: int = 3) -> list[str]:
        return [name for name, _ in self.item_counts.most_common(n)]

    def category_share(self, category: str) -> float:
        return self.category_counts[category] / self.order_count if self.order_count else 0.0


def popularity_30d(session: Session) -> dict[int, float]:
    """近 30 天已取餐單數 → log 正規化到 0～1（大隻佬有一年多歷史，用 log 才不會一家獨大）。"""
    since = utc_now() - timedelta(days=30)
    orders = session.exec(
        select(Order.store_id).where(Order.status == OrderStatus.picked_up, Order.picked_up_at >= since)
    ).all()
    counts = Counter(orders)
    if not counts:
        return {}
    top = math.log(1 + max(counts.values()))
    return {sid: math.log(1 + c) / top for sid, c in counts.items()}


# ---------------------------------------------------------------------------
# 主函式
# ---------------------------------------------------------------------------


def recommend(
    session: Session,
    phone: str | None,
    lat: float | None = None,
    lng: float | None = None,
    hour: int | None = None,
) -> Recommendations:
    now_hour = hour if hour is not None else datetime.now(BUSINESS_TZ).hour
    meal = meal_of_hour(now_hour)
    origin = (lat, lng) if lat is not None and lng is not None else None
    ref = origin or NCCU_GATE

    # 被管理員隱藏的店不推薦
    stores = {s.id: store_to_read(session, s) for s in session.exec(select(Store).where(Store.is_hidden == False)).all()}  # noqa: E712
    menus: dict[int, list[MenuItem]] = defaultdict(list)
    for m in session.exec(select(MenuItem).where(MenuItem.is_available == True)).all():  # noqa: E712
        menus[m.store_id].append(m)
    profile = Profile(session, phone, stores)
    pop = popularity_30d(session)
    favorites = profile.top_items()

    def km(s: StoreRead) -> float:
        if s.latitude is None or s.longitude is None:
            return DIST_SCALE_KM
        return haversine_km(ref, (s.latitude, s.longitude))

    def sells_favorite(s: StoreRead) -> str | None:
        for fav in favorites:
            if any(item_matches(fav, m.name) for m in menus[s.id]):
                return fav
        return None

    def taste(s: StoreRead) -> float:
        return 0.6 * profile.category_share(s.category) + 0.4 * (sells_favorite(s) is not None)

    def make(s: StoreRead, score: float, code: str, **params: str | int | float) -> RecItem:
        return RecItem(store=s, distance_m=round(km(s) * 1000), score=round(score, 3), reason=Reason(code=code, params=params))

    open_stores = [s for s in stores.values() if s.is_open]
    rows: list[RecRow] = []

    # ---- 第 1 排：現在不用等 ----
    third = (lambda s: pop.get(s.id, 0.0)) if profile.cold else taste
    no_wait: list[RecItem] = []
    for s in open_stores:
        if s.estimated_wait_minutes >= NO_WAIT_MAX_MIN:
            continue
        score = (
            0.45 * wait_score(s.estimated_wait_minutes) + 0.20 * dist_score(km(s))
            + 0.15 * time_score(s, meal) + 0.20 * third(s)
        )
        no_wait.append(make(s, score, "no_wait", wait=s.estimated_wait_minutes, meal=meal if time_score(s, meal) == 1.0 else ""))
    no_wait.sort(key=lambda r: -r.score)
    rows.append(RecRow(key="no_wait", items=no_wait[:ROW_LIMIT]))

    if profile.cold:
        # ---- 冷啟動：大家常點 ----
        shown = {r.store.id for r in rows[0].items}
        popular: list[RecItem] = []
        for s in open_stores:
            if s.id in shown or s.estimated_wait_minutes > POPULAR_MAX_WAIT:
                continue
            score = 0.50 * pop.get(s.id, 0.0) + 0.30 * wait_score(s.estimated_wait_minutes) + 0.20 * dist_score(km(s))
            popular.append(make(s, score, "popular", wait=s.estimated_wait_minutes))
        popular.sort(key=lambda r: -r.score)
        rows.append(RecRow(key="popular", items=popular[:ROW_LIMIT]))
    else:
        # ---- 第 2 排：跟你常吃的很像（分流）----
        liked = [stores[sid] for sid, _ in profile.store_counts.most_common(3) if sid in stores]
        top_count = max(profile.store_counts.values())
        best: dict[int, RecItem] = {}
        for L in liked:
            weight = profile.store_counts[L.id] / top_count
            busy = L.is_open and L.estimated_wait_minutes >= BUSY_MIN
            for s in open_stores:
                if s.id == L.id:
                    continue
                # 共同品項用「你常點的名字」（牛肉麵），不用對方菜單上的長名字（原汁牛肉麵）
                shared_item = next((f for f in favorites if any(item_matches(f, m.name) for m in menus[s.id])), None)
                sim = store_similarity(L, s, shared_item is not None)
                if sim < SIMILAR_MIN:
                    continue
                swap = busy and L.estimated_wait_minutes - s.estimated_wait_minutes >= SWAP_GAIN_MIN and s.estimated_wait_minutes <= SWAP_MAX_WAIT
                score = (
                    0.40 * sim * weight + 0.30 * wait_score(s.estimated_wait_minutes)
                    + 0.15 * dist_score(km(s)) + 0.10 * time_score(s, meal) + (0.25 if swap else 0.0)
                )
                shared = shared_item or max(store_keywords(L) & store_keywords(s), key=len, default=L.category)
                if swap:
                    item = make(s, score, "similar_swap", liked=L.name, liked_wait=L.estimated_wait_minutes, shared=shared, wait=s.estimated_wait_minutes)
                elif not L.is_open:
                    item = make(s, score, "similar_closed", liked=L.name, shared=shared, wait=s.estimated_wait_minutes)
                else:
                    item = make(s, score, "similar", liked=L.name, shared=shared, wait=s.estimated_wait_minutes)
                if s.id not in best or item.score > best[s.id].score:
                    best[s.id] = item
        similar = sorted(best.values(), key=lambda r: -r.score)[:ROW_LIMIT]
        rows.append(RecRow(key="similar", items=similar))

        # ---- 第 3 排：換換口味 ----
        tried = set(profile.category_counts)
        user_price = profile.avg_unit_price
        best_by_cat: dict[str, RecItem] = {}
        for s in open_stores:
            if s.category in tried or s.estimated_wait_minutes > NEW_TASTE_MAX_WAIT:
                continue
            mid = median([m.price for m in menus[s.id]])
            price_fit = 0.5
            if mid and user_price:
                price_fit = max(0.0, 1.0 - abs(math.log(mid / user_price)) / math.log(2.5))
            score = (
                0.40 * wait_score(s.estimated_wait_minutes) + 0.20 * dist_score(km(s))
                + 0.20 * time_score(s, meal) + 0.20 * price_fit
            )
            item = make(s, score, "try_new", category=s.category, wait=s.estimated_wait_minutes)
            if s.category not in best_by_cat or item.score > best_by_cat[s.category].score:
                best_by_cat[s.category] = item
        new_taste = sorted(best_by_cat.values(), key=lambda r: -r.score)[:ROW_LIMIT]
        rows.append(RecRow(key="try_new", items=new_taste))

    return Recommendations(
        cold_start=profile.cold,
        meal=meal,
        hour=now_hour,
        reference="user" if origin else "nccu_gate",
        profile=RecProfile(
            order_count=profile.order_count,
            top_stores=[stores[sid].name for sid, _ in profile.store_counts.most_common(3) if sid in stores],
            top_categories=[c for c, _ in profile.category_counts.most_common(3)],
            top_items=favorites,
            avg_unit_price=profile.avg_unit_price,
        ),
        rows=[r for r in rows if r.items],
    )
