"""
preferences.py —— 學生口味偏好（註冊小問卷）：選項定義、儲存、以及推薦用的判斷函式。

四個問題，全部選填、之後都能改：
  1. 喜歡吃什麼（店家類別，複選）
  2. 一餐願意花多少（預算區間）
  3. 願意走多遠（5 / 10 / 15+ 分鐘）
  4. 飲食限制（不吃辣 / 素食 / 不吃牛 / 不吃海鮮，複選）

這支檔案只放「規則」，打分數的地方在 recommend.py。每條規則都寫得很直白，方便課堂上解釋。

═══════════════ 偏好怎麼影響推薦 ═══════════════
  口味   喜歡的類別 → taste 訊號。沒有點餐紀錄時 taste = 該類別有沒有被你選到（1 或 0）；
         有點餐紀錄時 taste = 0.7 × 點餐紀錄的口味 + 0.3 × 偏好類別。
  價位   預算區間 → price_fit（0～1）。菜單中位價落在區間內 = 1，超出越多越低；
         有填預算時，每一排的分數 = 0.85 × 原本分數 + 0.15 × price_fit。
  距離   走路分鐘 → 距離分數的「滿分距離」：5 分 = 0.4 公里、10 分 = 0.8、15+ = 1.2（原本的預設）；
         超過 1.5 倍的店直接不推薦（5、10 分鐘才有；剩不到 3 家開著的店就不過濾）。
  飲食   用菜單品項名稱 + 店名 / 類別 / 標籤的關鍵字判斷（資料庫沒有「素食」「辣度」欄位）：
         整家店幾乎都踩雷 → 不推薦；只有部分品項踩雷 → 保留，但分數乘 0.9。
         ⚠️ 這是關鍵字比對，不是保證，點餐前還是要看品項。
"""

from dataclasses import dataclass
from datetime import datetime
import math

from sqlmodel import Session, select

from app.models import PreferenceRead, PreferenceWrite, StudentPreference, utc_now

# 預算區間：key → (下限, 上限)，單位 NT$ / 一餐
BUDGETS: dict[str, tuple[int, float]] = {
    "under80": (0, 80),
    "80_120": (80, 120),
    "120_180": (120, 180),
    "over180": (180, math.inf),
}

# 走路分鐘 → (距離滿分的公里數, 超過幾公里就不推薦；None = 不過濾)
WALK: dict[int, tuple[float, float | None]] = {
    5: (0.4, 0.6),
    10: (0.8, 1.2),
    15: (1.2, None),
}
WALK_MIN_OPEN_STORES = 3  # 過濾後開著的店少於這個數就放棄距離過濾，免得推薦一片空白

DIETS = ("no_spicy", "vegetarian", "no_beef", "no_seafood")

# 飲食關鍵字（比對品項名稱；店名 / 類別 / 標籤也比對）
DIET_AVOID_WORDS: dict[str, tuple[str, ...]] = {
    "no_spicy": ("辣", "紅油", "泡菜"),
    "no_beef": ("牛",),
    "no_seafood": ("海鮮", "蝦", "魚", "蚵", "花枝", "鮭", "章魚", "蛤"),
}
# 素食：品項沒有這些肉類字、而且有蔬食字（或是飲料 / 蛋奶類）才算「有素食選擇」
MEAT_WORDS = (
    "牛", "豬", "雞", "鴨", "肉", "排", "腿", "魚", "蝦", "海鮮", "肥腸", "叉燒", "燒臘", "獅子頭",
    "火腿", "鮪", "蚵", "培根", "香腸", "鍋貼", "水餃", "餛飩", "抄手", "三寶", "叉", "燒",
)
VEG_WORDS = ("素", "蔬", "青菜", "沙拉", "蛋餅", "薯泥", "滷蛋", "奶茶", "烏龍", "紅茶", "綠茶", "鮮奶", "豆花")

VEG_MIN_SHARE = 0.5  # 素食品項要占菜單一半以上；不到一半但有明確的「素 / 蔬」品項 → 保留，分數 × 0.9
PARTIAL_PENALTY = 0.9
PRICE_WEIGHT = 0.15
HISTORY_WEIGHT = 0.7  # 有點餐紀錄時，口味 = 0.7 × 點餐 + 0.3 × 偏好


# ---------------------------------------------------------------------------
# 讀寫
# ---------------------------------------------------------------------------


def _split(raw: str) -> list[str]:
    return [x for x in raw.split(",") if x]


def clean(data: PreferenceWrite) -> PreferenceWrite:
    """驗證 + 整理：類別去重 / 去空白 / 限長度；預算、走路分鐘、飲食限制只收已知的值。"""
    from fastapi import HTTPException

    cats: list[str] = []
    for c in data.categories:
        c = c.strip()
        if not c or "," in c or len(c) > 20:
            raise HTTPException(status_code=422, detail="類別名稱不正確")
        if c not in cats:
            cats.append(c)
    if data.budget is not None and data.budget not in BUDGETS:
        raise HTTPException(status_code=422, detail="預算選項不正確")
    if data.walk_minutes is not None and data.walk_minutes not in WALK:
        raise HTTPException(status_code=422, detail="走路時間選項不正確")
    diets: list[str] = []
    for d in data.diet:
        if d not in DIETS:
            raise HTTPException(status_code=422, detail="飲食限制選項不正確")
        if d not in diets:
            diets.append(d)
    return PreferenceWrite(categories=cats, budget=data.budget, walk_minutes=data.walk_minutes, diet=diets)


def to_read(row: StudentPreference | None) -> PreferenceRead:
    if row is None:
        return PreferenceRead(is_set=False, categories=[], budget=None, walk_minutes=None, diet=[], updated_at=None)
    return PreferenceRead(
        is_set=True, categories=_split(row.categories), budget=row.budget,
        walk_minutes=row.walk_minutes, diet=_split(row.diet), updated_at=row.updated_at,
    )


def get_row(session: Session, account_id: int) -> StudentPreference | None:
    return session.exec(select(StudentPreference).where(StudentPreference.account_id == account_id)).first()


def save(session: Session, account_id: int, data: PreferenceWrite) -> StudentPreference:
    data = clean(data)
    row = get_row(session, account_id) or StudentPreference(account_id=account_id)
    row.categories = ",".join(data.categories)
    row.budget = data.budget
    row.walk_minutes = data.walk_minutes
    row.diet = ",".join(data.diet)
    row.updated_at = utc_now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def clear(session: Session, account_id: int) -> None:
    row = get_row(session, account_id)
    if row is not None:
        session.delete(row)
        session.commit()


# ---------------------------------------------------------------------------
# 推薦用：把偏好變成可以直接用的判斷
# ---------------------------------------------------------------------------


@dataclass
class Prefs:
    categories: set[str]
    budget: str | None
    walk_minutes: int | None
    diet: list[str]

    @property
    def active(self) -> bool:
        return bool(self.categories or self.budget or self.walk_minutes or self.diet)

    @property
    def walk_scale_km(self) -> float | None:
        return WALK[self.walk_minutes][0] if self.walk_minutes in WALK else None

    @property
    def walk_cutoff_km(self) -> float | None:
        return WALK[self.walk_minutes][1] if self.walk_minutes in WALK else None


def load_prefs(session: Session, account_id: int | None) -> Prefs | None:
    if account_id is None:
        return None
    row = get_row(session, account_id)
    if row is None:
        return None
    prefs = Prefs(set(_split(row.categories)), row.budget, row.walk_minutes, _split(row.diet))
    return prefs if prefs.active else None


def price_fit(median_price: float | None, budget: str | None) -> float:
    """菜單中位價 vs 預算區間：區間內 = 1；超出上限越多越低（1.6 倍 = 0）；比下限便宜只輕微扣（最低 0.6）。"""
    if budget not in BUDGETS or not median_price:
        return 0.5
    lo, hi = BUDGETS[budget]
    if median_price > hi:
        return max(0.0, 1.0 - math.log(median_price / hi) / math.log(1.6))
    if median_price < lo:
        return max(0.6, 1.0 - math.log(lo / median_price) / math.log(3))
    return 1.0


def in_budget(median_price: float | None, budget: str | None) -> bool:
    """「在你的預算內」= 菜單中位價不超過區間上限。"""
    return budget in BUDGETS and median_price is not None and median_price <= BUDGETS[budget][1]


def _hits(words: tuple[str, ...], text: str) -> bool:
    return any(w in text for w in words)


def diet_verdict(diet: list[str], store_text: str, item_names: list[str]) -> tuple[str, bool]:
    """
    回傳 (結果, 有素食選擇)。結果：
      "exclude"  整家店幾乎都踩雷（店名 / 類別 / 標籤直接命中，或一半以上品項命中）→ 不推薦
      "penalty"  只有部分品項踩雷 → 保留但 ×0.9
      "ok"       沒問題
    素食：素食品項占一半以上 → ok；不到一半但有明確的「素 / 蔬」品項 → penalty；其餘 → exclude。
    """
    if not diet:
        return "ok", False
    n = len(item_names)
    verdict = "ok"
    for d in diet:
        if d in DIET_AVOID_WORDS:
            words = DIET_AVOID_WORDS[d]
            bad = sum(_hits(words, name) for name in item_names)
            if _hits(words, store_text) or (n and bad / n >= 0.5):
                return "exclude", False
            if bad:
                verdict = "penalty"
    has_veg = False
    if "vegetarian" in diet:
        veg_names = [name for name in item_names if _hits(VEG_WORDS, name) and (not _hits(MEAT_WORDS, name) or "素" in name or "蔬" in name)]
        explicit = any("素" in name or "蔬" in name for name in veg_names)
        share = len(veg_names) / n if n else 0.0
        if share < VEG_MIN_SHARE and not explicit:
            return "exclude", False  # 沒有素食品項，或只有一兩樣配菜（燙青菜、滷蛋）
        has_veg = True
        if share < VEG_MIN_SHARE:  # 有明確的素食品項（蔬食餐盒）但不到一半 → 保留、小扣分
            verdict = "penalty"
    return verdict, has_veg
