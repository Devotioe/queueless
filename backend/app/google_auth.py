"""
google_auth.py —— 政大 Google 登入：驗證前端（Google Identity Services）拿到的 ID token。

流程：
  1. 前端的「用 Google 登入」按鈕（Google Identity Services）登入成功後，拿到一串 ID token（JWT，由 Google 簽名）。
  2. 前端把它 POST 給 /auth/google。這裡呼叫 Google 的 tokeninfo 端點：Google 會幫我們檢查簽名和是否過期，
     並回傳 token 裡的內容（email、姓名、aud……）。
  3. 我們自己再檢查：
       - aud（這個 token 是發給誰的）必須等於我們的 GOOGLE_CLIENT_ID（防止拿別的網站的 token 來登入）
       - iss 是 accounts.google.com；token 沒過期
       - email 已驗證，而且結尾是政大網域（預設 @g.nccu.edu.tw 和 @nccu.edu.tw）；token 若有 hd（Workspace 網域）也要是政大
  4. 通過後由 routers/auth.py 找出 / 建立學生帳號，發我們自己的 session token（和手機密碼登入完全一樣）。

設定（環境變數，或專案根目錄的 .env，.env 已在 .gitignore）：
  GOOGLE_CLIENT_ID         Google OAuth「網頁應用程式」的 Client ID（不是秘密，但沒設就不顯示 Google 登入按鈕）
  GOOGLE_ALLOWED_DOMAINS   選填，允許的 email 網域（逗號分隔），預設 g.nccu.edu.tw,nccu.edu.tw
沒設 GOOGLE_CLIENT_ID 時 /auth/google 回 404，手機 + 密碼登入完全照舊。

驗證函式 verify_google_id_token 在測試裡可以直接 monkeypatch 掉 fetch_tokeninfo，不用連網。
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from app.ai_recommend import load_dotenv

load_dotenv()  # 讀 .env（真正的環境變數優先）

TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
DEFAULT_ALLOWED_DOMAINS = ("g.nccu.edu.tw", "nccu.edu.tw")
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
TOKENINFO_TIMEOUT_SECONDS = 8
CLOCK_SKEW_SECONDS = 30

GOOGLE_OFF = "尚未設定 Google 登入"
GOOGLE_INVALID = "Google 登入驗證失敗，請重新登入"
GOOGLE_EXPIRED = "Google 登入已過期，請重新登入"
GOOGLE_UNREACHABLE = "連不到 Google 驗證服務，請稍後再試"
GOOGLE_WRONG_DOMAIN = "請用政大 Google 帳號（@g.nccu.edu.tw）登入"


class GoogleAuthError(Exception):
    """驗證失敗；status 是要回給前端的 HTTP 狀態碼，detail 是（中文）訊息。"""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str  # Google 帳號的永久識別碼（不會變，email 可能會變）
    email: str
    name: str


def client_id() -> str:
    return (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()


def enabled() -> bool:
    return bool(client_id())


def allowed_domains() -> tuple[str, ...]:
    raw = os.environ.get("GOOGLE_ALLOWED_DOMAINS") or ""
    domains = tuple(d.strip().lower().lstrip("@") for d in raw.split(",") if d.strip())
    return domains or DEFAULT_ALLOWED_DOMAINS


def fetch_tokeninfo(id_token: str) -> dict:
    """請 Google 驗證 ID token 的簽名與有效期，回傳 token 內容。無效 → 401；連不到 Google → 503。
    （測試時 monkeypatch 這個函式。）"""
    url = f"{TOKENINFO_URL}?{urllib.parse.urlencode({'id_token': id_token})}"
    try:
        with urllib.request.urlopen(url, timeout=TOKENINFO_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # Google 對過期 / 偽造 / 格式錯誤的 token 都回 400
        raise GoogleAuthError(401, GOOGLE_INVALID) from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise GoogleAuthError(503, GOOGLE_UNREACHABLE) from e
    if not isinstance(data, dict):
        raise GoogleAuthError(401, GOOGLE_INVALID)
    return data


def _truthy(value) -> bool:
    return value is True or str(value).lower() == "true"


def verify_google_id_token(id_token: str) -> GoogleIdentity:
    """驗證 ID token 並回傳身分；任何一項不合格都丟 GoogleAuthError。"""
    expected_aud = client_id()
    if not expected_aud:
        raise GoogleAuthError(404, GOOGLE_OFF)
    if not id_token or len(id_token) > 4096:
        raise GoogleAuthError(401, GOOGLE_INVALID)

    claims = fetch_tokeninfo(id_token)

    if claims.get("aud") != expected_aud:  # 不是發給我們這個網站的 token
        raise GoogleAuthError(401, GOOGLE_INVALID)
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleAuthError(401, GOOGLE_INVALID)
    try:
        expires = int(claims.get("exp", 0))
    except (TypeError, ValueError):
        expires = 0
    if expires + CLOCK_SKEW_SECONDS < time.time():
        raise GoogleAuthError(401, GOOGLE_EXPIRED)

    sub = str(claims.get("sub") or "")
    email = str(claims.get("email") or "").strip().lower()
    if not sub or not email or "@" not in email:
        raise GoogleAuthError(401, GOOGLE_INVALID)
    if not _truthy(claims.get("email_verified")):
        raise GoogleAuthError(403, GOOGLE_WRONG_DOMAIN)

    domains = allowed_domains()
    if email.rsplit("@", 1)[1] not in domains:
        raise GoogleAuthError(403, GOOGLE_WRONG_DOMAIN)
    hosted = str(claims.get("hd") or "").strip().lower()
    if hosted and hosted not in domains:
        raise GoogleAuthError(403, GOOGLE_WRONG_DOMAIN)

    name = str(claims.get("name") or "").strip() or email.split("@")[0]
    return GoogleIdentity(sub=sub, email=email, name=name[:30])
