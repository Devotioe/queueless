"""
config.py —— 所有「可以調整的數字」都集中放在這裡。

想改擁擠顏色的門檻、回報有效時間、點數規則，只要改這個檔案就好，不用到處找。
"""

# ---------------------------------------------------------------------------
# 擁擠程度（顏色）門檻：依「預估等待分鐘數」決定
#   等待 < GREEN_MAX_MINUTES           → green  綠色（人少，快去！）
#   GREEN_MAX_MINUTES ~ YELLOW_MAX_MINUTES → yellow 黃色（普通）
#   等待 > YELLOW_MAX_MINUTES          → red    紅色（很擠，晚點再去）
# ---------------------------------------------------------------------------
import os


def _env_int(name: str, default: int) -> int:
    """讀環境變數（整數）；沒設定或格式錯誤就用預設值。demo.sh 會用它把有效時間拉長。"""
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


GREEN_MAX_MINUTES = 10
YELLOW_MAX_MINUTES = 20

# ---------------------------------------------------------------------------
# 群眾回報（學生回報排隊狀況）
# ---------------------------------------------------------------------------
# 只採用最近幾分鐘內的回報，太舊的回報不準
# （demo.sh 會設 QUEUELESS_REPORT_WINDOW_MINUTES=240，避免簡報途中資料過期變成「尚無資料」）
REPORT_WINDOW_MINUTES = _env_int("QUEUELESS_REPORT_WINDOW_MINUTES", 30)
# 最多拿最近幾筆回報來平均
REPORT_AVERAGE_COUNT = 5
# 學生只回報「排隊人數」時，用「每人大約幾分鐘」換算成等待時間
MINUTES_PER_PERSON_IN_LINE = 1.0
# 同一位學生對同一家店，至少要隔幾分鐘才能再拿一次點數（防止洗點數）
REPORT_COOLDOWN_MINUTES = 10

# ---------------------------------------------------------------------------
# 店家手動設定的等待時間，多久之後就「過期」不再採用
# ---------------------------------------------------------------------------
STORE_MANUAL_WAIT_VALID_MINUTES = _env_int("QUEUELESS_MANUAL_WAIT_MINUTES", 30)

# ---------------------------------------------------------------------------
# 點數：每筆被採納的回報給幾點；簡報上的兌換規則是 15 點 = 折抵 NT$5
# ---------------------------------------------------------------------------
POINTS_PER_REPORT = 5
POINTS_PER_DISCOUNT = 15
DISCOUNT_NTD = 5
