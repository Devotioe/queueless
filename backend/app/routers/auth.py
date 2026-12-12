"""
routers/auth.py —— 註冊、登入、登出、目前登入的帳號、改密碼。網址都以 /auth 開頭。
細節（密碼雜湊、token）見 app/auth.py。
"""

import re
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlmodel import Session, select

from app import google_auth
from app.auth import (
    UNUSABLE_PASSWORD,
    account_phone,
    account_to_read,
    bearer,
    check_password_rules,
    create_session,
    current_account,
    current_student,
    has_usable_password,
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
    GoogleConfig,
    GoogleCredential,
    GoogleLoginResult,
    LoginRequest,
    LoginResult,
    PasswordChange,
    PhoneSet,
    RegisterRequest,
    Role,
)
from app.phone import normalize_name, normalize_phone

router = APIRouter(prefix="/auth", tags=["登入 Auth"])

WRONG_LOGIN = "帳號或密碼錯誤"
PHONE_TAKEN = "這支手機已經註冊過了，請直接登入"
PHONE_TAKEN_LINK = "這支手機已經註冊過了。請用手機和密碼登入那個帳號，再到「我的 → 帳號」綁定 Google"
PHONE_ALREADY_SET = "這個帳號已經設定手機了"
GOOGLE_TAKEN = "這個 Google 帳號已經綁定到別的帳號了"
GOOGLE_ALREADY_LINKED = "這個帳號已經綁定 Google 了"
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
    # 只用 Google 登入、還沒設過密碼的帳號：不用舊密碼，直接設定（身分已經由 Google 證明）
    if has_usable_password(account) and not verify_password(data.old_password, account.password_hash):
        raise HTTPException(status_code=400, detail="舊密碼不對")
    check_password_rules(data.new_password)
    account.password_hash = hash_password(data.new_password)
    session.add(account)
    revoke_sessions(session, account.id, keep_token=creds.credentials if creds else None)
    session.commit()


# ---------------------------------------------------------------------------
# 政大 Google 登入（細節見 app/google_auth.py）
# ---------------------------------------------------------------------------


def _verified_identity(data: GoogleCredential) -> google_auth.GoogleIdentity:
    try:
        return google_auth.verify_google_id_token(data.credential)
    except google_auth.GoogleAuthError as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e


@router.get("/google/config", response_model=GoogleConfig)
def google_config():
    """前端用：有沒有開 Google 登入、要用哪個 Client ID（Client ID 不是秘密）。沒設 GOOGLE_CLIENT_ID 就 enabled = false。"""
    if not google_auth.enabled():
        return GoogleConfig(enabled=False)
    return GoogleConfig(enabled=True, client_id=google_auth.client_id(), allowed_domains=list(google_auth.allowed_domains()))


@router.post("/google", response_model=GoogleLoginResult)
def google_login(data: GoogleCredential, session: Session = Depends(get_session)):
    """用 Google ID token 登入（只收政大 email）。第一次登入會自動建立學生帳號（is_new = true）；
    之後用同一個 Google 帳號就是登入同一個帳號。回傳的 token 和手機密碼登入一樣。"""
    identity = _verified_identity(data)
    account = session.exec(select(Account).where(Account.google_sub == identity.sub)).first()
    is_new = account is None
    if account is None:
        if session.exec(select(Account).where(Account.email == identity.email)).first():
            raise HTTPException(status_code=409, detail=GOOGLE_TAKEN)
        account = Account(
            role=Role.student,
            login=f"google-{secrets.token_hex(8)}",  # 還沒有手機：先用隨機帳號，設好手機後換成手機
            display_name=identity.name,
            password_hash=UNUSABLE_PASSWORD,
            email=identity.email,
            google_sub=identity.sub,
        )
        session.add(account)
        session.commit()
        session.refresh(account)
    elif not account.is_active:
        raise HTTPException(status_code=403, detail="這個帳號已被停用")
    elif account.email != identity.email:
        account.email = identity.email  # 學校改過 email：跟著更新（身分以 sub 為準）
        session.add(account)
        session.commit()
        session.refresh(account)
    token, expires = create_session(session, account)
    return GoogleLoginResult(
        token=token,
        expires_at=expires,
        account=account_to_read(session, account),
        is_new=is_new,
        needs_phone=account_phone(account) is None,
    )


@router.post("/google/link", response_model=AccountRead)
def google_link(
    data: GoogleCredential,
    account: Account = Depends(current_student),
    session: Session = Depends(get_session),
):
    """已用手機登入的學生，把自己的政大 Google 帳號綁上來（之後兩種方式都能登入同一個帳號、同一份訂單和點數）。"""
    if account.google_sub is not None:
        raise HTTPException(status_code=409, detail=GOOGLE_ALREADY_LINKED)
    identity = _verified_identity(data)
    taken = session.exec(
        select(Account).where((Account.google_sub == identity.sub) | (Account.email == identity.email))
    ).first()
    if taken is not None:
        raise HTTPException(status_code=409, detail=GOOGLE_TAKEN)
    account.google_sub = identity.sub
    account.email = identity.email
    session.add(account)
    session.commit()
    session.refresh(account)
    return account_to_read(session, account)


@router.post("/phone", response_model=AccountRead)
def set_phone(data: PhoneSet, account: Account = Depends(current_student), session: Session = Depends(get_session)):
    """用 Google 登入、還沒有手機的學生設定手機（之後訂單和點數都靠這支手機）。
    手機已經被註冊成帳號 → 409（請改用手機登入那個帳號再綁 Google）。這支手機以前點過的訂單 / 點數會自動接上。
    注意：和手機註冊一樣，目前不做簡訊驗證。"""
    if account_phone(account) is not None:
        raise HTTPException(status_code=409, detail=PHONE_ALREADY_SET)
    phone = normalize_phone(data.phone, required=True)
    if session.exec(select(Account).where(Account.login == phone)).first():
        raise HTTPException(status_code=409, detail=PHONE_TAKEN_LINK)
    account.login = phone
    session.add(account)
    session.commit()
    session.refresh(account)
    return account_to_read(session, account)
