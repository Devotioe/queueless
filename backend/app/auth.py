"""
auth.py —— 登入驗證（Supabase + Google 帳號）。

前端用 Supabase 登入 Google 之後，每個請求都會帶 `Authorization: Bearer <JWT>`。
JWT 是 Supabase 簽名過的「通行證」，裡面寫著 email 和姓名。我們用 Supabase 公開的金鑰（JWKS）
檢查簽名，確認不是偽造的，再確認 email 可以登入：
  - 政大學生帳號（@g.nccu.edu.tw，config.ALLOWED_EMAIL_DOMAIN）：學生端、店家端都能用
  - 其他 Google 帳號（例如店家老闆的 Gmail）：只有被填在某家店 owner_email 的才能登入，只用來管理店家

沒設定 SUPABASE_URL（config.AUTH_ENABLED = False）時完全不檢查，current_user 一律回傳 None，
本機 demo 跟以前一樣不用登入。
"""

from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func
from sqlmodel import Session, select

from app import config
from app.database import get_session
from app.models import Store

# auto_error=False：沒帶 Authorization 時不要直接報錯，交給下面的函式決定
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    email: str
    name: str
    is_student: bool  # 政大學生帳號；False = 用其他 Google 帳號登入的店長


@lru_cache
def _jwks_client() -> jwt.PyJWKClient:
    """Supabase 的公開金鑰清單；PyJWKClient 會快取，不會每個請求都重新下載。"""
    return jwt.PyJWKClient(f"{config.SUPABASE_URL}/auth/v1/.well-known/jwks.json")


def _decode(token: str) -> dict:
    try:
        key = _jwks_client().get_signing_key_from_jwt(token)
        return jwt.decode(token, key.key, algorithms=["ES256", "RS256"], audience="authenticated")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="登入已過期，請重新登入")


def is_store_owner(session: Session, email: str) -> bool:
    statement = select(Store.id).where(func.lower(Store.owner_email) == email).limit(1)
    return session.exec(statement).first() is not None


def token_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> CurrentUser | None:
    """
    只檢查通行證，不管能不能用這個系統。
    - 沒啟用登入：回傳 None（不檢查）
    - 有啟用但沒登入或通行證無效：401
    """
    if not config.AUTH_ENABLED:
        return None
    if credentials is None:
        raise HTTPException(status_code=401, detail="請先用政大 Google 帳號登入")

    claims = _decode(credentials.credentials)
    email = str(claims.get("email", "")).lower()
    metadata = claims.get("user_metadata") or {}
    name = metadata.get("full_name") or metadata.get("name") or email.split("@")[0]
    return CurrentUser(email=email, name=str(name)[:30], is_student=email.endswith("@" + config.ALLOWED_EMAIL_DOMAIN))


def current_user(
    user: CurrentUser | None = Depends(token_user),
    session: Session = Depends(get_session),
) -> CurrentUser | None:
    """取得目前登入的使用者；不是政大帳號、也不是任何一家店的店長：403。"""
    if user is not None and not user.is_student and not is_store_owner(session, user.email):
        raise HTTPException(status_code=403, detail="請用政大 Google 帳號（@g.nccu.edu.tw）登入；店家請用已指定為店長的帳號")
    return user


def login_required(user: CurrentUser | None = Depends(current_user)) -> CurrentUser:
    """只給「登入後才有意義」的 API 用（例如 /me/points）；沒啟用登入時這些 API 不存在。"""
    if user is None:
        raise HTTPException(status_code=404, detail="沒有啟用登入")
    return user
