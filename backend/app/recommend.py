"""
recommend.py —— 「為你推薦」：規則式加權打分（這支程式本身不是 AI 模型，也沒有呼叫任何 LLM）。
「AI 推薦」（ai_recommend.py）會拿這裡算出的結果當候選名單，再請 OpenAI 重排並寫理由；沒有 key 時就直接用這裡的結果。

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

═══════════════ 口味偏好（註冊小問卷，選填）═══════════════
學生在註冊後的小問卷（或人像頁「口味偏好」）填的東西，只要有填就會帶進來。規則的細節和關鍵字在 app/preferences.py。

  過濾   飲食限制（不吃辣 / 素食 / 不吃牛 / 不吃海鮮）：整家店幾乎都踩雷 → 不推薦；部分品項踩雷 → 分數 × 0.9。
         走路距離 5 / 10 分鐘：超過 0.6 / 1.2 公里的店不推薦（15+ 不過濾；剩不到 3 家就不過濾）。
  距離   dist 的滿分距離由 1.2 公里改成走路分鐘 × 80 公尺：5 分 = 0.4、10 分 = 0.8、15+ = 1.2 公里。
  預算   每一排的分數 = 0.85 × 原本分數 + 0.15 × price_fit（菜單中位價落在預算區間 = 1，超出越多越低）。
         「換換口味」排原本的 price 項直接改用預算區間。
  口味   taste：冷啟動 = 0.7 × 是不是你喜歡的類別 + 0.3 × 人氣（取代第 1 排的 pop）；
         有點餐紀錄 = 0.7 × 點餐口味 + 0.3 × 偏好類別。「換換口味」排偏好的類別 +0.15。
  新的一排【符合你的喜好】（有選類別才有）：只看你喜歡的類別、等待 ≤ 25 分鐘，
         分數 = 0.35·wait + 0.25·dist + 0.15·time + 0.25·pop（再套預算微調）。

Google 星等  有星等的店，每一排的分數 × (1 + 0.05 × (星等 − 4))，最多 ±5%，只是輕微的品質參考；沒有星等的店不調整。

每家店可能帶小標籤 badges：fav_category（你喜歡的類別）、in_budget（在你的預算內，菜單中位價 ≤ 預算上限）、
walkable（在你願意走的距離內）、veg_option（有素食品項）。沒填偏好的人完全不受影響。

休息中的店一律不推薦（除了在「很像」那排當作「替代對象」的說明）。
理由用代碼 + 參數回傳（reason.code / reason.params），由前端依語言翻成中文或英文。
"""

import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlmodel import Session, SQLModel, select

from app import clock
from app.models import MenuItem, Order, OrderItem, OrderStatus, Store, StoreRead, utc_now
from app.preferences import (
    HISTORY_WEIGHT,
    PARTIAL_PENALTY,
    PRICE_WEIGHT,
    WALK_MIN_OPEN_STORES,
    Prefs,
    diet_verdict,
    in_budget,
    price_fit as budget_fit,
)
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
PREF_MAX_WAIT = 25  # 「符合你的喜好」排：等超過 25 分鐘的先不推（可以和第 1 排重複，符合偏好又不用等的店兩排都會出現）
ROW_LIMIT = 5
RATING_WEIGHT = 0.05  # Google 星等最多 ±5% 的輕微分數調整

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
    # 偏好小標籤（有填小問卷才會有）：fav_category 你喜歡的類別 / in_budget 在你的預算內 /
    # walkable 在你願意走的距離內 / veg_option 有素食品項
    badges: list[str] = []


class RecRow(SQLModel):
    key: str  # no_wait / pref_match / popular / similar / try_new
    items: list[RecItem]


class RecProfile(SQLModel):
    order_count: int
    top_stores: list[str]
    top_categories: list[str]
    top_items: list[str]
    avg_unit_price: int | None


class PrefSummary(SQLModel):
    """這次推薦用了哪些偏好、因此過濾掉幾家店（給畫面顯示「已依你的偏好調整」）。"""

    categories: list[str]
    budget: str | None
    walk_minutes: int | None
    diet: list[str]
    filtered_out: list[str]  # 被飲食限制 / 距離過濾掉的店名


class Recommendations(SQLModel):
    prefs: PrefSummary | None = None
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
    prefs: Prefs | None = None,
    row_limit: int = ROW_LIMIT,
) -> Recommendations:
    limit = row_limit  # 每一排最多幾家（AI 推薦要更大的候選池時會調大）
    now_hour = hour if hour is not None else clock.local_now().hour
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

    dist_scale = (prefs.walk_scale_km if prefs else None) or DIST_SCALE_KM  # 走路分鐘 → 距離滿分的公里數

    def km(s: StoreRead) -> float:
        if s.latitude is None or s.longitude is None:
            return dist_scale
        return haversine_km(ref, (s.latitude, s.longitude))

    def dscore(s: StoreRead) -> float:
        return max(0.0, 1.0 - km(s) / dist_scale)

    # ---- 偏好：飲食限制 / 走路距離先過濾，再用預算、類別調分數（規則見 app/preferences.py）----
    has_veg: set[int] = set()
    partial: set[int] = set()
    filtered_out: list[str] = []
    if prefs:
        for s in list(stores.values()):
            if not s.open_now:
                continue
            verdict, veg = diet_verdict(prefs.diet, store_words(s), [m.name for m in menus[s.id]])
            if veg:
                has_veg.add(s.id)
            if verdict == "penalty":
                partial.add(s.id)
            elif verdict == "exclude":
                filtered_out.append(s.name)
                del stores[s.id]
        cutoff = prefs.walk_cutoff_km
        if cutoff is not None:
            near = [
                s for s in stores.values()
                if s.open_now and s.latitude is not None and s.longitude is not None
                and haversine_km(ref, (s.latitude, s.longitude)) <= cutoff
            ]
            if len(near) >= WALK_MIN_OPEN_STORES:  # 剩太少家就不過濾距離
                for s in list(stores.values()):
                    if s.latitude is None or s.longitude is None:
                        continue
                    if haversine_km(ref, (s.latitude, s.longitude)) > cutoff:
                        filtered_out.append(s.name)
                        del stores[s.id]

    mid_price = {sid: median([m.price for m in ms]) for sid, ms in menus.items()}

    def adjust(s: StoreRead, score: float, with_price: bool = True) -> float:
        """偏好微調：有填預算 → 0.85 × 分數 + 0.15 × 價位吻合；部分品項踩到飲食限制 → × 0.9。"""
        if prefs and prefs.budget and with_price:
            score = (1 - PRICE_WEIGHT) * score + PRICE_WEIGHT * budget_fit(mid_price.get(s.id), prefs.budget)
        if s.id in partial:
            score *= PARTIAL_PENALTY
        # Google 星等（輕微加分）：分數 × (1 + 0.05 × (星等 − 4) / 1)，4.0 星不變，5.0 星 ×1.05，3.0 星 ×0.95；沒有星等不調整
        if s.rating is not None:
            score *= 1 + RATING_WEIGHT * max(-1.0, min(1.0, s.rating - 4.0))
        return score

    def badges(s: StoreRead) -> list[str]:
        out: list[str] = []
        if not prefs:
            return out
        if s.category in prefs.categories:
            out.append("fav_category")
        if prefs.budget and in_budget(mid_price.get(s.id), prefs.budget):
            out.append("in_budget")
        if prefs.walk_minutes and km(s) <= dist_scale:
            out.append("walkable")
        if s.id in has_veg:
            out.append("veg_option")
        return out

    def sells_favorite(s: StoreRead) -> str | None:
        for fav in favorites:
            if any(item_matches(fav, m.name) for m in menus[s.id]):
                return fav
        return None

    def taste(s: StoreRead) -> float:
        history = 0.6 * profile.category_share(s.category) + 0.4 * (sells_favorite(s) is not None)
        if prefs and prefs.categories:  # 有點餐紀錄時：0.7 × 點餐口味 + 0.3 × 偏好類別
            return HISTORY_WEIGHT * history + (1 - HISTORY_WEIGHT) * (s.category in prefs.categories)
        return history

    def cold_taste(s: StoreRead) -> float:
        """冷啟動（沒點過餐）：有選喜歡的類別就用 0.7 × 偏好類別 + 0.3 × 人氣，沒有就只看人氣。"""
        if prefs and prefs.categories:
            return 0.7 * (s.category in prefs.categories) + 0.3 * pop.get(s.id, 0.0)
        return pop.get(s.id, 0.0)

    def make(s: StoreRead, score: float, code: str, **params: str | int | float) -> RecItem:
        return RecItem(store=s, distance_m=round(km(s) * 1000), score=round(score, 3), reason=Reason(code=code, params=params), badges=badges(s))

    open_stores = [s for s in stores.values() if s.open_now]
    rows: list[RecRow] = []

    # ---- 第 1 排：現在不用等 ----
    third = cold_taste if profile.cold else taste
    no_wait: list[RecItem] = []
    for s in open_stores:
        if s.estimated_wait_minutes >= NO_WAIT_MAX_MIN:
            continue
        score = adjust(s, (
            0.45 * wait_score(s.estimated_wait_minutes) + 0.20 * dscore(s)
            + 0.15 * time_score(s, meal) + 0.20 * third(s)
        ))
        no_wait.append(make(s, score, "no_wait", wait=s.estimated_wait_minutes, meal=meal if time_score(s, meal) == 1.0 else ""))
    no_wait.sort(key=lambda r: -r.score)
    rows.append(RecRow(key="no_wait", items=no_wait[:limit]))

    # ---- 符合你的喜好（有選喜歡的類別才有）：類別是門檻，再看等待、距離、時段、人氣，預算照樣微調 ----
    if prefs and prefs.categories:
        matched: list[RecItem] = []
        for s in open_stores:
            if s.category not in prefs.categories or s.estimated_wait_minutes > PREF_MAX_WAIT:
                continue
            score = adjust(s, (
                0.35 * wait_score(s.estimated_wait_minutes) + 0.25 * dscore(s)
                + 0.15 * time_score(s, meal) + 0.25 * pop.get(s.id, 0.0)
            ))
            matched.append(make(s, score, "pref_match", category=s.category, wait=s.estimated_wait_minutes))
        matched.sort(key=lambda r: -r.score)
        rows.append(RecRow(key="pref_match", items=matched[:limit]))

    if profile.cold:
        # ---- 冷啟動：大家常點 ----
        shown = {r.store.id for r in rows[0].items}
        popular: list[RecItem] = []
        for s in open_stores:
            if s.id in shown or s.estimated_wait_minutes > POPULAR_MAX_WAIT:
                continue
            score = adjust(s, 0.50 * pop.get(s.id, 0.0) + 0.30 * wait_score(s.estimated_wait_minutes) + 0.20 * dscore(s))
            popular.append(make(s, score, "popular", wait=s.estimated_wait_minutes))
        popular.sort(key=lambda r: -r.score)
        rows.append(RecRow(key="popular", items=popular[:limit]))
    else:
        # ---- 第 2 排：跟你常吃的很像（分流）----
        liked = [stores[sid] for sid, _ in profile.store_counts.most_common(3) if sid in stores]
        top_count = max(profile.store_counts.values())
        best: dict[int, RecItem] = {}
        for L in liked:
            weight = profile.store_counts[L.id] / top_count
            busy = L.open_now and L.estimated_wait_minutes >= BUSY_MIN
            for s in open_stores:
                if s.id == L.id:
                    continue
                # 共同品項用「你常點的名字」（牛肉麵），不用對方菜單上的長名字（原汁牛肉麵）
                shared_item = next((f for f in favorites if any(item_matches(f, m.name) for m in menus[s.id])), None)
                sim = store_similarity(L, s, shared_item is not None)
                if sim < SIMILAR_MIN:
                    continue
                swap = busy and L.estimated_wait_minutes - s.estimated_wait_minutes >= SWAP_GAIN_MIN and s.estimated_wait_minutes <= SWAP_MAX_WAIT
                score = adjust(s, (
                    0.40 * sim * weight + 0.30 * wait_score(s.estimated_wait_minutes)
                    + 0.15 * dscore(s) + 0.10 * time_score(s, meal) + (0.25 if swap else 0.0)
                ))
                shared = shared_item or max(store_keywords(L) & store_keywords(s), key=len, default=L.category)
                if swap:
                    item = make(s, score, "similar_swap", liked=L.name, liked_wait=L.estimated_wait_minutes, shared=shared, wait=s.estimated_wait_minutes)
                elif not L.open_now:
                    item = make(s, score, "similar_closed", liked=L.name, shared=shared, wait=s.estimated_wait_minutes)
                else:
                    item = make(s, score, "similar", liked=L.name, shared=shared, wait=s.estimated_wait_minutes)
                if s.id not in best or item.score > best[s.id].score:
                    best[s.id] = item
        similar = sorted(best.values(), key=lambda r: -r.score)[:limit]
        rows.append(RecRow(key="similar", items=similar))

        # ---- 第 3 排：換換口味 ----
        tried = set(profile.category_counts)
        user_price = profile.avg_unit_price
        best_by_cat: dict[str, RecItem] = {}
        for s in open_stores:
            if s.category in tried or s.estimated_wait_minutes > NEW_TASTE_MAX_WAIT:
                continue
            mid = mid_price.get(s.id)
            price_fit = 0.5
            if prefs and prefs.budget:  # 有填預算 → 用預算區間；沒有才用你平均點的單價
                price_fit = budget_fit(mid, prefs.budget)
            elif mid and user_price:
                price_fit = max(0.0, 1.0 - abs(math.log(mid / user_price)) / math.log(2.5))
            score = adjust(s, (
                0.40 * wait_score(s.estimated_wait_minutes) + 0.20 * dscore(s)
                + 0.20 * time_score(s, meal) + 0.20 * price_fit
                + (0.15 if prefs and s.category in prefs.categories else 0.0)  # 偏好的類別還沒吃過 → 加分
            ), with_price=False)
            item = make(s, score, "try_new", category=s.category, wait=s.estimated_wait_minutes)
            if s.category not in best_by_cat or item.score > best_by_cat[s.category].score:
                best_by_cat[s.category] = item
        new_taste = sorted(best_by_cat.values(), key=lambda r: -r.score)[:limit]
        rows.append(RecRow(key="try_new", items=new_taste))

    return Recommendations(
        prefs=PrefSummary(
            categories=sorted(prefs.categories), budget=prefs.budget, walk_minutes=prefs.walk_minutes,
            diet=prefs.diet, filtered_out=filtered_out,
        ) if prefs else None,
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
