"""
config.py —— 所有「可以調整的數字」都集中放在這裡。

想改擁擠顏色的門檻、預設製作時間、點數規則，只要改這個檔案就好，不用到處找。

【新設計：系統接管所有點餐（像麥當勞）】
線上預購和現場櫃台點餐都進同一個系統、共用每家店每天的取餐號碼。
所以擁擠程度（紅綠燈）完全由「還沒做好的訂單數 × 每單製作分鐘」算出來，
不再採用任何學生回報。
"""

import os


def _env_int(name: str, default: int) -> int:
    """讀環境變數（整數）；沒設定或格式錯誤就用預設值。"""
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


# ---------------------------------------------------------------------------
# 擁擠程度（顏色）門檻：依「預估等待分鐘數」決定
#   等待 < GREEN_MAX_MINUTES               → green  綠色（人少，快去！）
#   GREEN_MAX_MINUTES ~ YELLOW_MAX_MINUTES → yellow 黃色（普通）
#   等待 > YELLOW_MAX_MINUTES              → red    紅色（很擠，晚點再去）
# 預估等待 = 這家店「還沒做好的訂單數（已下單 + 製作中）」× 每單製作分鐘
# ---------------------------------------------------------------------------
GREEN_MAX_MINUTES = 10
YELLOW_MAX_MINUTES = 20

# ---------------------------------------------------------------------------
# 每單製作分鐘
# ---------------------------------------------------------------------------
# 新店家沒有特別設定時，每張訂單大約幾分鐘（每家店可以在店家端自己改）
DEFAULT_PREP_MINUTES = 3
# 是否用「最近做好的訂單實際花了幾分鐘」來微調（開始製作 → 做好了 的時間）
PREP_LEARNING_ENABLED = os.getenv("QUEUELESS_PREP_LEARNING", "1") != "0"
# 至少要有幾筆、最多看最近幾筆、只看最近幾分鐘內做好的訂單
PREP_LEARNING_MIN_SAMPLES = 3
PREP_LEARNING_MAX_SAMPLES = 10
PREP_LEARNING_WINDOW_MINUTES = _env_int("QUEUELESS_PREP_LEARNING_WINDOW_MINUTES", 180)
# 實際時間只能把店家設定值調到 0.5 倍 ~ 2 倍之間（避免店家連按兩下「做好了」把估計弄成 0 分）
PREP_LEARNING_MIN_FACTOR = 0.5
PREP_LEARNING_MAX_FACTOR = 2.0

# ---------------------------------------------------------------------------
# 取餐後回饋（比預估早 / 晚幾分鐘）→ 只用來校正「個別訂單的預計完成時間」，不影響紅綠燈
# ---------------------------------------------------------------------------
FEEDBACK_WINDOW_MINUTES = _env_int("QUEUELESS_FEEDBACK_WINDOW_MINUTES", 7 * 24 * 60)  # 看最近 7 天
FEEDBACK_MAX_SAMPLES = 20  # 最多看最近幾筆
FEEDBACK_MIN_SAMPLES = 3  # 至少幾筆才開始校正
FEEDBACK_MAX_ADJUST_MINUTES = 10  # 校正上限 ±10 分鐘
# 學生端下拉選單的分鐘選項（0 = 準時，另外可選）
FEEDBACK_MINUTE_OPTIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 25, 30)


def feedback_allowed_deltas() -> set[int]:
    """允許的 delta_minutes：0（準時）以及 ± 下拉選單裡的分鐘。"""
    return {0, *FEEDBACK_MINUTE_OPTIONS, *(-m for m in FEEDBACK_MINUTE_OPTIONS)}

# ---------------------------------------------------------------------------
# 取餐號碼：每家店每天從 1 開始編號（以台灣時間 UTC+8 換日）
# ---------------------------------------------------------------------------
BUSINESS_UTC_OFFSET_HOURS = 8

# ---------------------------------------------------------------------------
# 點數：有填手機的訂單「取餐完成」時自動加點；兌換規則是 15 點 = 折抵 NT$5
# ---------------------------------------------------------------------------
POINTS_PER_ORDER = 5
# 取餐後回饋「比預估早 / 晚幾分鐘」再給幾點（每張訂單一次）
POINTS_PER_FEEDBACK = 3
POINTS_PER_DISCOUNT = 15
DISCOUNT_NTD = 5

# ---------------------------------------------------------------------------
# 登入（Supabase + 政大 Google 帳號）
# 沒設定 SUPABASE_URL 時不需要登入：學生自己輸入姓名和手機、店家自己選店（本機 demo 用）。
# 設定之後：學生點餐、查點數要用政大 Google 帳號登入；店家只能管理 owner_email 是自己的店。
# ---------------------------------------------------------------------------
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
AUTH_ENABLED = bool(SUPABASE_URL)
# 只接受這個網域的 email（Google 登入畫面的限制只是提示，真正的檢查在後端）
ALLOWED_EMAIL_DOMAIN = "g.nccu.edu.tw"  # 政大學生的 Google 帳號網域
