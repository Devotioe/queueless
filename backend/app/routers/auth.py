"""
routers/auth.py —— 註冊、登入、登出、目前登入的帳號、改密碼。網址都以 /auth 開頭。
細節（密碼雜湊、token）見 app/auth.py。
"""

import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlmodel import Session, select

from app.auth import (
    account_to_read,
    bearer,
    check_password_rules,
    create_session,
    current_account,
    hash_password,
    revoke_sessions,
    token_hash,
    verify_password,
)
from app.database import get_session
from app.models import (
    Account,
    AccountRead,
    AuthSession,
    LoginRequest,
    LoginResult,
    PasswordChange,
    RegisterRequest,
    Role,
)
from app.phone import normalize_name, normalize_phone

router = APIRouter(prefix="/auth", tags=["登入 Auth"])

WRONG_LOGIN = "帳號或密碼錯誤"
PHONE_TAKEN = "這支手機已經註冊過了，請直接登入"
WRONG_PORTAL = {
    Role.student: "這裡是學生端，請用學生帳號（手機）登入",
    Role.store: "這裡是店家端，請用店家帳號登入",
    Role.admin: "這裡是管理端，請用管理員帳號登入",
}


def login_key(raw: str) -> str:
    """看起來像手機就正規化成 09xxxxxxxx，否則當帳號名稱（不分大小寫）。"""
    raw = raw.strip()
    if re.fullmatch(r"[\d\s\-+()]+", raw):
        try:
            return normalize_phone(raw, required=True) or raw
        except HTTPException:
            return raw
    return raw.lower()


@router.post("/register", response_model=LoginResult, status_code=201)
def register(data: RegisterRequest, session: Session = Depends(get_session)):
    """學生自己註冊（手機 + 姓名 + 密碼），成功直接登入。之前用這支手機點過的訂單和點數都會接上。"""
    phone = normalize_phone(data.phone, required=True)
    name = normalize_name(data.name, required=True)
    check_password_rules(data.password)
    if session.exec(select(Account).where(Account.login == phone)).first():
        raise HTTPException(status_code=409, detail=PHONE_TAKEN)
    account = Account(role=Role.student, login=phone, display_name=name, password_hash=hash_password(data.password))
    session.add(account)
    session.commit()
    session.refresh(account)
    token, expires = create_session(session, account)
    return LoginResult(token=token, expires_at=expires, account=account_to_read(session, account))


@router.post("/login", response_model=LoginResult)
def login(data: LoginRequest, session: Session = Depends(get_session)):
    """登入：學生用手機，店家 / 管理員用帳號名稱。portal 可以限制「這個前端只收哪種角色」（管理員可以登入店家端）。"""
    account = session.exec(select(Account).where(Account.login == login_key(data.login))).first()
    if account is None or not verify_password(data.password, account.password_hash):
        raise HTTPException(status_code=401, detail=WRONG_LOGIN)
    if not account.is_active:
        raise HTTPException(status_code=403, detail="這個帳號已被停用")
    if data.portal is not None:
        allowed = {data.portal} | ({Role.admin} if data.portal == Role.store else set())
        if account.role not in allowed:
            raise HTTPException(status_code=403, detail=WRONG_PORTAL[data.portal])
    token, expires = create_session(session, account)
    return LoginResult(token=token, expires_at=expires, account=account_to_read(session, account))


@router.post("/logout", status_code=204)
def logout(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
):
    """登出：刪掉這個 token（沒帶或已失效也回 204，前端照樣清掉就好）。"""
    if creds and creds.credentials:
        row = session.exec(select(AuthSession).where(AuthSession.token_hash == token_hash(creds.credentials))).first()
        if row:
            session.delete(row)
            session.commit()


@router.get("/me", response_model=AccountRead)
def me(account: Account = Depends(current_account), session: Session = Depends(get_session)):
    """目前登入的帳號。"""
    return account_to_read(session, account)


@router.post("/password", status_code=204)
def change_password(
    data: PasswordChange,
    account: Account = Depends(current_account),
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
):
    """改密碼：要輸入舊密碼。改完後其他裝置的登入會被登出，目前這個保留。"""
    if not verify_password(data.old_password, account.password_hash):
        raise HTTPException(status_code=400, detail="舊密碼不對")
    check_password_rules(data.new_password)
    account.password_hash = hash_password(data.new_password)
    session.add(account)
    revoke_sessions(session, account.id, keep_token=creds.credentials if creds else None)
    session.commit()
