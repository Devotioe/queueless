"""
auth.py —— 帳號登入（課堂等級，沒有用任何外部服務）。

密碼：PBKDF2-HMAC-SHA256（Python 內建 hashlib，不用多裝套件）+ 每個帳號各自的隨機 salt，
     存成 "pbkdf2_sha256$迭代次數$salt$雜湊"。資料庫裡沒有明碼密碼。
Token：登入成功產生 32 bytes 的隨機 token 給前端，前端之後每個請求都帶
     `Authorization: Bearer <token>`。資料庫只存 token 的 SHA-256，就算資料庫外流也不能直接拿來登入。
     token 7 天後過期；登出、停用帳號、重設密碼都會讓舊 token 失效。

⚠️ 這是課堂 demo 等級：走的是一般 HTTP（沒有 HTTPS），同一個網路上的人理論上可以攔截 token。
   正式上線要加 HTTPS、登入次數限制等。

Google 登入：見 app/google_auth.py（驗證 Google 的 ID token）與 routers/auth.py（/auth/google）。
     驗證成功後一樣發我們自己的 session token，之後的請求和手機密碼登入完全相同。

角色與權限：
  student  學生：自己的訂單、點數、回饋
  store    店家：只能管理自己綁定的那一家店（/store/{自己的 id}/...）
  admin    管理員：/admin/... 全部；店家端只能看營運資料，看不到店家的營收報表和成本
"""

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from app.database import get_session
from app.models import Account, AccountRead, AuthSession, Role, Store, utc_now

PBKDF2_ITERATIONS = 120_000
TOKEN_DAYS = 7
MIN_PASSWORD_LENGTH = 6

NOT_LOGGED_IN = "請先登入"
SESSION_EXPIRED = "登入已過期，請重新登入"
FORBIDDEN = "沒有權限"
WRONG_STORE = "這個帳號不能管理這家店"
STORE_ONLY_FINANCIALS = "店家的營收和成本只有這家店自己的帳號能看"
PHONE_REQUIRED = "請先設定手機號碼（訂單和點數都靠手機）"
PASSWORD_TOO_SHORT = f"密碼至少要 {MIN_PASSWORD_LENGTH} 個字"

# 只用 Google 登入的帳號沒有密碼：存一個永遠對不上的值（verify_password 會因為格式不對直接回 False）
UNUSABLE_PASSWORD = "!google-only"

# auto_error=False：沒帶 token 時由我們自己回 401（訊息比較好懂）
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ITERATIONS).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
    return hmac.compare_digest(check, digest)  # 固定時間比較，避免時間差攻擊


def has_usable_password(account: Account) -> bool:
    return account.password_hash != UNUSABLE_PASSWORD


PHONE_LOGIN_RE = re.compile(r"09\d{8}")


def account_phone(account: Account) -> str | None:
    """學生帳號的手機（= login）；Google 登入還沒設手機的學生、店家、管理員都是 None。訂單和點數都靠這個手機。"""
    if account.role == Role.student and PHONE_LOGIN_RE.fullmatch(account.login):
        return account.login
    return None


def check_password_rules(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=422, detail=PASSWORD_TOO_SHORT)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def as_utc(dt: datetime) -> datetime:
    # SQLite 讀回來的時間沒有時區，存的時候是 UTC
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def create_session(session: Session, account: Account) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    expires = utc_now() + timedelta(days=TOKEN_DAYS)
    session.add(AuthSession(token_hash=token_hash(token), account_id=account.id, expires_at=expires))
    session.commit()
    return token, expires


def revoke_sessions(session: Session, account_id: int, keep_token: str | None = None) -> None:
    keep = token_hash(keep_token) if keep_token else None
    for s in session.exec(select(AuthSession).where(AuthSession.account_id == account_id)).all():
        if s.token_hash != keep:
            session.delete(s)


def account_to_read(session: Session, account: Account) -> AccountRead:
    store = session.get(Store, account.store_id) if account.store_id else None
    return AccountRead(
        id=account.id,
        role=account.role,
        login=account.login,
        display_name=account.display_name,
        phone=account_phone(account),
        email=account.email,
        google_linked=account.google_sub is not None,
        has_password=has_usable_password(account),
        store_id=account.store_id,
        store_name=store.name if store else None,
        is_active=account.is_active,
        created_at=as_utc(account.created_at),
    )


# ---------------------------------------------------------------------------
# FastAPI 依賴：在路由參數寫 `account: Account = Depends(current_account)` 就會自動檢查登入
# ---------------------------------------------------------------------------


def optional_account(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> Account | None:
    """有帶有效 token 就回傳帳號，沒帶就回 None（給公開頁面用，例如推薦）。帶了但無效 → 401。"""
    if creds is None or not creds.credentials:
        return None
    row = session.exec(select(AuthSession).where(AuthSession.token_hash == token_hash(creds.credentials))).first()
    if row is None or as_utc(row.expires_at) < utc_now():
        raise HTTPException(status_code=401, detail=SESSION_EXPIRED)
    account = session.get(Account, row.account_id)
    if account is None or not account.is_active:
        raise HTTPException(status_code=401, detail=SESSION_EXPIRED)
    return account


def current_account(account: Account | None = Depends(optional_account)) -> Account:
    if account is None:
        raise HTTPException(status_code=401, detail=NOT_LOGGED_IN)
    return account


def current_student(account: Account = Depends(current_account)) -> Account:
    if account.role != Role.student:
        raise HTTPException(status_code=403, detail="請用學生帳號登入")
    return account


def current_admin(account: Account = Depends(current_account)) -> Account:
    if account.role != Role.admin:
        raise HTTPException(status_code=403, detail=FORBIDDEN)
    return account


def store_financials_access(store_id: int, account: Account = Depends(current_account)) -> Account:
    """店家的財務資料（營收 / 成本 / 盈餘報表、品項成本）只有綁定這家店的店家帳號能看。
    管理員也不行：店家的營收和成本是店家的隱私。"""
    if account.role == Role.store and account.store_id == store_id:
        return account
    raise HTTPException(status_code=403, detail=STORE_ONLY_FINANCIALS)


def store_access(store_id: int, account: Account = Depends(current_account)) -> Account:
    """/store/{store_id}/... 用：店家帳號只能管自己那家店；管理員可以看任何一家。"""
    if account.role == Role.admin:
        return account
    if account.role == Role.store and account.store_id == store_id:
        return account
    raise HTTPException(status_code=403, detail=WRONG_STORE)
