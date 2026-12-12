"""店家營收 / 成本是店家的隱私：管理端看不到，只有店家自己的帳號看得到。"""


def hdr(r):
    return {"Authorization": f"Bearer {r.json()['token']}"}


def login(client, name, pw, portal):
    r = client.post("/auth/login", json={"login": name, "password": pw, "portal": portal})
    assert r.status_code == 200
    return hdr(r)


def test_admin_overview_has_no_revenue(client):
    adm = login(client, "admin", "admin123", "admin")
    r = client.get("/admin/overview", headers=adm)
    assert r.status_code == 200
    data = r.json()
    assert "today_revenue" not in data
    assert "today_orders" in data and "top_stores" in data
    for s in data["top_stores"]:
        assert "revenue" not in s and "orders" in s
    assert "revenue" not in r.text


def test_admin_cannot_read_store_financials(client):
    adm = login(client, "admin", "admin123", "admin")
    store = login(client, "store6", "store123", "store")
    other = login(client, "store2", "store123", "store")

    # 店家自己：報表照常，含營收
    rep = client.get("/store/6/report", headers=store)
    assert rep.status_code == 200 and "revenue" in rep.json()["totals"]
    menu = client.get("/store/6/menu", headers=store)
    assert menu.status_code == 200 and any(m["unit_cost"] is not None for m in menu.json())

    # 管理員：報表 403、不能改成本、菜單不回傳成本
    assert client.get("/store/6/report", headers=adm).status_code == 403
    item = menu.json()[0]
    assert client.patch(f"/store/6/menu/{item['id']}/cost", json={"unit_cost": 10}, headers=adm).status_code == 403
    adm_menu = client.get("/store/6/menu", headers=adm)
    assert adm_menu.status_code == 200 and all(m["unit_cost"] is None for m in adm_menu.json())
    prep = client.patch(f"/store/6/menu/{item['id']}/prep", json={"default_prep_minutes": 5}, headers=adm)
    assert prep.status_code == 200 and prep.json()["unit_cost"] is None

    # 別家店的店家帳號一樣不行
    assert client.get("/store/6/report", headers=other).status_code == 403

    # 管理員仍可看店家營運資料
    assert client.get("/store/6", headers=adm).status_code == 200
    assert client.get("/store/6/orders", headers=adm).status_code == 200
