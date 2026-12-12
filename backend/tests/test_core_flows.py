"""回歸測試：Google 登入加進來之後，原本的手機 + 密碼註冊 / 登入、問卷、點餐、人氣榜都要照常運作。"""


def hdr(r):
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_register_login_logout(client):
    r = client.post("/auth/register", json={"phone": "0911-222-333", "name": "小華", "password": "secret1"})
    assert r.status_code == 201
    acc = r.json()["account"]
    assert acc["phone"] == "0911222333" and acc["email"] is None and acc["google_linked"] is False and acc["has_password"] is True
    assert client.post("/auth/register", json={"phone": "0911222333", "name": "x", "password": "secret1"}).status_code == 409
    assert client.post("/auth/login", json={"login": "0911222333", "password": "bad-pass"}).status_code == 401
    ok = client.post("/auth/login", json={"login": "0911 222 333", "password": "secret1", "portal": "student"})
    assert ok.status_code == 200
    assert client.get("/auth/me", headers=hdr(ok)).json()["display_name"] == "小華"
    assert client.post("/auth/logout", headers=hdr(ok)).status_code == 204
    assert client.get("/auth/me", headers=hdr(ok)).status_code == 401


def test_change_password_needs_old_password(client):
    r = client.post("/auth/register", json={"phone": "0911000999", "name": "改密碼", "password": "secret1"})
    h = hdr(r)
    assert client.post("/auth/password", json={"old_password": "wrong", "new_password": "secret2"}, headers=h).status_code == 400
    assert client.post("/auth/password", json={"old_password": "", "new_password": "secret2"}, headers=h).status_code == 400
    assert client.post("/auth/password", json={"old_password": "secret1", "new_password": "secret2"}, headers=h).status_code == 204
    assert client.post("/auth/login", json={"login": "0911000999", "password": "secret2"}).status_code == 200


def test_store_and_admin_login_unchanged(client):
    assert client.post("/auth/login", json={"login": "store6", "password": "store123", "portal": "store"}).status_code == 200
    assert client.post("/auth/login", json={"login": "admin", "password": "admin123", "portal": "admin"}).status_code == 200
    assert client.post("/auth/login", json={"login": "store6", "password": "store123", "portal": "student"}).status_code == 403


def test_onboarding_prefs_order_and_points(client):
    r = client.post("/auth/register", json={"phone": "0922333444", "name": "點餐人", "password": "secret1"})
    h = hdr(r)
    assert client.get("/preferences", headers=h).json()["is_set"] is False
    before = client.get("/customers/0922333444/points", headers=h).json()["balance"]  # 種子資料裡可能已有這支手機的點數
    assert client.put("/preferences", json={"categories": ["便當"], "budget": "under80", "walk_minutes": 5, "diet": ["no_spicy"]}, headers=h).status_code == 200
    assert client.get("/recommendations", headers=h).status_code == 200

    store = client.get("/stores").json()[0]
    menu = client.get(f"/stores/{store['id']}/menu").json()
    order = client.post("/orders", json={"store_id": store["id"], "items": [{"menu_item_id": menu[0]["id"], "quantity": 2}]}, headers=h)
    assert order.status_code == 201, order.text
    oid = order.json()["id"]
    assert client.post("/orders", json={"store_id": store["id"], "items": [{"menu_item_id": menu[0]["id"]}]}).status_code == 401
    adm = client.post("/auth/login", json={"login": "admin", "password": "admin123"})
    for status in ("preparing", "ready", "picked_up"):
        assert client.patch(f"/store/{store['id']}/orders/{oid}/status", json={"status": status}, headers=hdr(adm)).status_code == 200
    assert client.get("/customers/0922333444/points", headers=h).json()["balance"] == before + 5
    # 別人的手機查不到
    assert client.get("/customers/0912345678/points", headers=h).status_code == 403


def test_leaderboard_and_public_endpoints(client):
    for kind in ("food", "drink"):
        r = client.get(f"/leaderboard?kind={kind}&limit=10")
        assert r.status_code == 200
        body = r.json()
        assert body["kind"] == kind and len(body["entries"]) > 0 and body["entries"][0]["rank"] == 1
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/stores").json()) >= 30


def test_ai_picks_fall_back_without_key(client):
    r = client.post("/recommendations/ai", json={"query": "拉麵"})
    assert r.status_code == 200 and r.json()["picks"]
