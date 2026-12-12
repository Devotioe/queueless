"""政大 Google 登入：驗證 ID token（mock Google）、建立 / 登入帳號、手機設定、綁定、第一次登入後的問卷。"""

import time
import uuid

import pytest

from app import google_auth

CLIENT_ID = "test-client-id.apps.googleusercontent.com"


def make_claims(**overrides):
    uid = uuid.uuid4().hex[:10]
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "sub": f"sub{uid}",
        "email": f"b{uid}@g.nccu.edu.tw",
        "email_verified": "true",
        "hd": "g.nccu.edu.tw",
        "name": "王小明",
        "exp": str(int(time.time()) + 3600),
    }
    claims.update(overrides)
    return {k: v for k, v in claims.items() if v is not None}


@pytest.fixture()
def fake_google(monkeypatch):
    """假的 Google tokeninfo：credential 字串 → claims。沒登記過的字串視為偽造（401）。"""
    table: dict[str, dict] = {}

    def fetch(token: str) -> dict:
        if token not in table:
            raise google_auth.GoogleAuthError(401, google_auth.GOOGLE_INVALID)
        return table[token]

    monkeypatch.setattr(google_auth, "fetch_tokeninfo", fetch)

    def issue(**overrides) -> tuple[str, dict]:
        claims = make_claims(**overrides)
        token = f"tok-{uuid.uuid4().hex}"
        table[token] = claims
        return token, claims

    return issue


def post_google(client, token, path="/auth/google", headers=None):
    return client.post(path, json={"credential": token}, headers=headers or {})


def bearer(result):
    return {"Authorization": f"Bearer {result['token']}"}


# ---------------------------------------------------------------- config


def test_config_enabled_and_disabled(client, monkeypatch):
    r = client.get("/auth/google/config").json()
    assert r["enabled"] is True and r["client_id"] == CLIENT_ID
    assert "g.nccu.edu.tw" in r["allowed_domains"] and "nccu.edu.tw" in r["allowed_domains"]
    monkeypatch.delenv("GOOGLE_CLIENT_ID")
    assert client.get("/auth/google/config").json() == {"enabled": False, "client_id": None, "allowed_domains": []}


def test_google_login_404_when_not_configured(client, monkeypatch, fake_google):
    token, _ = fake_google()
    monkeypatch.delenv("GOOGLE_CLIENT_ID")
    assert post_google(client, token).status_code == 404


# ---------------------------------------------------------------- 驗證 token


def test_valid_nccu_token_creates_student(client, fake_google):
    token, claims = fake_google()
    r = post_google(client, token)
    assert r.status_code == 200, r.text
    body = r.json()
    acc = body["account"]
    assert body["is_new"] is True and body["needs_phone"] is True
    assert acc["role"] == "student" and acc["email"] == claims["email"] and acc["google_linked"] is True
    assert acc["phone"] is None and acc["has_password"] is False and acc["display_name"] == "王小明"
    assert acc["login"].startswith("google-")
    # 發的是我們自己的 session token，可以直接用
    me = client.get("/auth/me", headers=bearer(body))
    assert me.status_code == 200 and me.json()["email"] == claims["email"]


def test_plain_nccu_staff_domain_allowed(client, fake_google):
    token, _ = fake_google(email="teacher@nccu.edu.tw", hd="nccu.edu.tw", sub="staff-sub-1")
    assert post_google(client, token).status_code == 200


def test_wrong_domain_rejected(client, fake_google):
    token, _ = fake_google(email="someone@gmail.com", hd=None)
    r = post_google(client, token)
    assert r.status_code == 403 and "政大" in r.json()["detail"]
    token, _ = fake_google(email="x@evil-nccu.edu.tw.example.com", hd=None)
    assert post_google(client, token).status_code == 403
    token, _ = fake_google(email="x@notg.nccu.edu.tw.evil.com", hd=None)
    assert post_google(client, token).status_code == 403


def test_wrong_hosted_domain_rejected(client, fake_google):
    token, _ = fake_google(email="x@g.nccu.edu.tw", hd="other.edu")
    assert post_google(client, token).status_code == 403


def test_unverified_email_rejected(client, fake_google):
    token, _ = fake_google(email_verified="false")
    assert post_google(client, token).status_code == 403


def test_wrong_audience_rejected(client, fake_google):
    token, _ = fake_google(aud="someone-elses-client.apps.googleusercontent.com")
    r = post_google(client, token)
    assert r.status_code == 401


def test_expired_token_rejected(client, fake_google):
    token, _ = fake_google(exp=str(int(time.time()) - 3600))
    r = post_google(client, token)
    assert r.status_code == 401 and "過期" in r.json()["detail"]


def test_wrong_issuer_and_garbage_rejected(client, fake_google):
    token, _ = fake_google(iss="https://evil.example.com")
    assert post_google(client, token).status_code == 401
    assert post_google(client, "not-a-real-token").status_code == 401  # tokeninfo 說無效
    assert client.post("/auth/google", json={"credential": ""}).status_code == 422
    assert client.post("/auth/google", json={}).status_code == 422


def test_missing_sub_or_email_rejected(client, fake_google):
    token, _ = fake_google(sub=None)
    assert post_google(client, token).status_code == 401
    token, _ = fake_google(email=None)
    assert post_google(client, token).status_code == 401


def test_custom_allowed_domains_env(client, fake_google, monkeypatch):
    monkeypatch.setenv("GOOGLE_ALLOWED_DOMAINS", "school.test")
    token, _ = fake_google(email="a@g.nccu.edu.tw")
    assert post_google(client, token).status_code == 403
    token, _ = fake_google(email="a@school.test", hd=None, sub="school-sub")
    assert post_google(client, token).status_code == 200


def test_fetch_tokeninfo_network_failure_maps_to_503(monkeypatch):
    import urllib.error
    import urllib.request

    def boom(*a, **k):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    with pytest.raises(google_auth.GoogleAuthError) as e:
        google_auth.fetch_tokeninfo("abc")
    assert e.value.status == 503


# ---------------------------------------------------------------- 第一次登入 → 手機 → 問卷 → 點餐


def test_first_login_phone_onboarding_and_order(client, fake_google):
    token, claims = fake_google()
    first = post_google(client, token).json()
    h = bearer(first)

    # 還沒設手機：不能點餐，推薦走冷啟動，但問卷可以存
    store = client.get("/stores").json()[0]
    menu = client.get(f"/stores/{store['id']}/menu").json()
    order_body = {"store_id": store["id"], "items": [{"menu_item_id": menu[0]["id"], "quantity": 1}]}
    r = client.post("/orders", json=order_body, headers=h)
    assert r.status_code == 409 and "手機" in r.json()["detail"]
    assert client.get("/recommendations", headers=h).status_code == 200

    # 設手機（接著前端會跳 #onboarding）
    assert client.post("/auth/phone", json={"phone": "0933-111-222"}, headers=h).json()["phone"] == "0933111222"
    assert client.post("/auth/phone", json={"phone": "0933111223"}, headers=h).status_code == 409  # 已經設過
    me = client.get("/auth/me", headers=h).json()
    assert me["phone"] == "0933111222" and me["login"] == "0933111222"

    before = client.get("/customers/0933111222/points", headers=h).json()["balance"]  # 種子資料可能已有這支手機的點數

    # 問卷
    put = client.put("/preferences", json={"categories": ["麵"], "budget": "80_120", "walk_minutes": 10, "diet": []}, headers=h)
    assert put.status_code == 200 and put.json()["is_set"] is True

    # 點餐、店家做好、取餐、點數
    r = client.post("/orders", json=order_body, headers=h)
    assert r.status_code == 201, r.text
    order = r.json()
    assert client.get(f"/orders/{order['id']}", headers=h).status_code == 200
    mine = client.get("/customers/0933111222/orders", headers=h).json()
    assert [o["id"] for o in mine] == [order["id"]]
    sh = admin_headers(client)
    for status in ("preparing", "ready", "picked_up"):
        assert client.patch(f"/store/{store['id']}/orders/{order['id']}/status", json={"status": status}, headers=sh).status_code == 200
    pts = client.get("/customers/0933111222/points", headers=h).json()
    assert pts["balance"] == before + 5

    # 再次用同一個 Google 帳號登入：同一個帳號、不是新的、不需要再問手機、看得到同一份訂單
    again = post_google(client, fake_google(sub=claims["sub"], email=claims["email"])[0]).json()
    assert again["is_new"] is False and again["needs_phone"] is False
    assert again["account"]["id"] == first["account"]["id"] and again["account"]["phone"] == "0933111222"
    assert client.get("/customers/0933111222/points", headers=bearer(again)).json()["balance"] == before + 5
    assert client.get("/preferences", headers=bearer(again)).json()["is_set"] is True


def admin_headers(client):
    r = client.post("/auth/login", json={"login": "admin", "password": "admin123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_phone_taken_by_password_account_then_link(client, fake_google):
    # 已有手機密碼帳號 0912345678（demo 學生）→ Google 新帳號不能搶這支手機
    token, claims = fake_google()
    g = post_google(client, token).json()
    r = client.post("/auth/phone", json={"phone": "0912345678"}, headers=bearer(g))
    assert r.status_code == 409 and "綁定 Google" in r.json()["detail"]
    # 正確做法：用手機登入那個帳號，再綁 Google
    demo = client.post("/auth/login", json={"login": "0912345678", "password": "demo1234", "portal": "student"}).json()
    token2, claims2 = fake_google()
    linked = post_google(client, token2, "/auth/google/link", bearer(demo))
    assert linked.status_code == 200 and linked.json()["email"] == claims2["email"] and linked.json()["phone"] == "0912345678"
    # 之後用 Google 就能進同一個帳號（已經有手機，不用再問）
    via_google = post_google(client, fake_google(sub=claims2["sub"], email=claims2["email"])[0]).json()
    assert via_google["is_new"] is False and via_google["needs_phone"] is False
    assert via_google["account"]["id"] == demo["account"]["id"]
    # 手機密碼照樣能登入
    assert client.post("/auth/login", json={"login": "0912345678", "password": "demo1234"}).status_code == 200
    # 不能重複綁、也不能綁到別人用過的 Google
    assert post_google(client, fake_google()[0], "/auth/google/link", bearer(demo)).status_code == 409


def test_link_requires_login_and_unique_google(client, fake_google):
    token, _ = fake_google()
    assert post_google(client, token, "/auth/google/link").status_code == 401
    taken_token, taken_claims = fake_google()
    post_google(client, taken_token)  # 這個 Google 已經是別人的帳號
    reg = client.post("/auth/register", json={"phone": "0955000111", "name": "手機人", "password": "secret1"}).json()
    r = post_google(client, fake_google(sub=taken_claims["sub"], email=taken_claims["email"])[0], "/auth/google/link", bearer(reg))
    assert r.status_code == 409


def test_set_password_for_google_only_account_enables_phone_login(client, fake_google):
    g = post_google(client, fake_google()[0]).json()
    h = bearer(g)
    assert client.post("/auth/phone", json={"phone": "0966222333"}, headers=h).status_code == 200
    # 還沒設密碼前，手機登入不行
    assert client.post("/auth/login", json={"login": "0966222333", "password": "anything"}).status_code == 401
    assert client.post("/auth/login", json={"login": "0966222333", "password": "!google-only"}).status_code == 401
    assert client.post("/auth/password", json={"old_password": "", "new_password": "newpass1"}, headers=h).status_code == 204
    assert client.get("/auth/me", headers=h).json()["has_password"] is True
    assert client.post("/auth/login", json={"login": "0966222333", "password": "newpass1"}).status_code == 200
    # 設過之後要舊密碼
    assert client.post("/auth/password", json={"old_password": "", "new_password": "another1"}, headers=h).status_code == 400


def test_google_account_cannot_use_store_or_admin_portals(client, fake_google):
    g = post_google(client, fake_google()[0]).json()
    h = bearer(g)
    assert client.get("/admin/accounts", headers=h).status_code == 403
    assert client.get("/store/6", headers=h).status_code == 403


def test_deactivated_google_account_blocked(client, fake_google):
    token, claims = fake_google()
    g = post_google(client, token).json()
    r = client.patch(f"/admin/accounts/{g['account']['id']}", json={"is_active": False}, headers=admin_headers(client))
    assert r.status_code == 200
    assert client.get("/auth/me", headers=bearer(g)).status_code == 401
    assert post_google(client, fake_google(sub=claims["sub"], email=claims["email"])[0]).status_code == 403


def test_admin_cannot_change_google_account_role(client, fake_google):
    g = post_google(client, fake_google()[0]).json()
    r = client.patch(f"/admin/accounts/{g['account']['id']}", json={"role": "admin"}, headers=admin_headers(client))
    assert r.status_code == 422
