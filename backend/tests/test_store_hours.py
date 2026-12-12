"""營業時間：開 / 休息、午晚兩段、公休日、跨午夜、下單 409、店家自己改時間、推薦不推休息中的店、demo 假時鐘、舊資料庫升級。

時間一律是台灣時間。2026-12-16 是週三（conftest 預設假裝現在是這天 12:10 並停住）。
"""

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import clock
from app.hours import HoursStatus, hours_status, validate_hours
from app.clock import BUSINESS_TZ

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_NOW = "2026-12-16 12:10"


@pytest.fixture()
def at():
    """at("2026-12-19 10:00") → 把後端的時鐘停在台灣時間那一刻；測完還原。"""

    def _set(text: str):
        clock.set_fake_now(text, freeze=True)

    yield _set
    clock.set_fake_now(DEFAULT_NOW, freeze=True)


def tw(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=BUSINESS_TZ)


def local(dt: datetime | None) -> str | None:
    return dt.astimezone(BUSINESS_TZ).strftime("%Y-%m-%d %H:%M") if dt else None


LUNCH_DINNER = {
    **{d: [["11:00", "14:00"], ["17:00", "20:00"]] for d in ("mon", "tue", "wed", "thu", "fri")},
    "sat": [],
    "sun": [],
}


# ---------------------------------------------------------------------------
# 純計算（app/hours.py）
# ---------------------------------------------------------------------------


def test_open_now_and_closing_time():
    s = hours_status(LUNCH_DINNER, tw("2026-12-16 12:10"))  # 週三中午
    assert s.has_hours and s.open_now
    assert local(s.closes_at) == "2026-12-16 14:00" and s.next_open_at is None
    assert s.today_ranges == [["11:00", "14:00"], ["17:00", "20:00"]]


def test_split_hours_gap_and_boundaries():
    # 午市和晚市中間休息：下次開門是今天 17:00
    s = hours_status(LUNCH_DINNER, tw("2026-12-16 15:00"))
    assert not s.open_now and local(s.next_open_at) == "2026-12-16 17:00" and s.closes_at is None
    # 開始那一分鐘算營業，結束那一分鐘算休息
    assert hours_status(LUNCH_DINNER, tw("2026-12-16 11:00")).open_now
    assert not hours_status(LUNCH_DINNER, tw("2026-12-16 10:59")).open_now
    assert hours_status(LUNCH_DINNER, tw("2026-12-16 13:59")).open_now
    assert not hours_status(LUNCH_DINNER, tw("2026-12-16 14:00")).open_now
    assert hours_status(LUNCH_DINNER, tw("2026-12-16 17:00")).open_now


def test_after_closing_goes_to_next_day_and_closed_days_skip_to_monday():
    s = hours_status(LUNCH_DINNER, tw("2026-12-16 21:00"))  # 週三晚上 → 明天 11:00
    assert not s.open_now and local(s.next_open_at) == "2026-12-17 11:00"
    s = hours_status(LUNCH_DINNER, tw("2026-12-18 20:30"))  # 週五收店 → 週六日公休 → 下週一
    assert not s.open_now and local(s.next_open_at) == "2026-12-21 11:00"
    s = hours_status(LUNCH_DINNER, tw("2026-12-19 12:00"))  # 週六：今天公休
    assert not s.open_now and s.today_ranges == [] and local(s.next_open_at) == "2026-12-21 11:00"


def test_overnight_range_counts_for_the_start_day():
    hours = {d: [] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
    hours["sat"] = [["17:30", "01:00"]]  # 週六晚上營業到週日凌晨 1 點（週日沒有自己的班）
    assert hours_status(hours, tw("2026-12-19 23:30")).open_now
    s = hours_status(hours, tw("2026-12-20 00:30"))  # 已經是週日，但還在週六那一班裡
    assert s.open_now and local(s.closes_at) == "2026-12-20 01:00" and s.today_ranges == []
    s = hours_status(hours, tw("2026-12-20 01:00"))
    assert not s.open_now and local(s.next_open_at) == "2026-12-26 17:30"
    assert not hours_status(hours, tw("2026-12-19 17:29")).open_now


def test_midnight_24_00_and_back_to_back_ranges_are_one_continuous_stretch():
    hours = {d: [] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
    hours["tue"] = [["18:00", "24:00"]]
    hours["wed"] = [["00:00", "02:00"]]
    s = hours_status(hours, tw("2026-12-15 23:59"))
    assert s.open_now and local(s.closes_at) == "2026-12-16 02:00"  # 週二 24:00 接週三 00:00，打烊是 02:00
    assert hours_status(hours, tw("2026-12-16 01:59")).open_now
    assert not hours_status(hours, tw("2026-12-16 02:00")).open_now


def test_no_hours_means_no_restriction_and_all_empty_means_closed_all_week():
    assert hours_status(None, tw("2026-12-16 03:00")) == HoursStatus(has_hours=False, open_now=True)
    assert hours_status("", tw("2026-12-16 03:00")).open_now
    closed = hours_status({d: [] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}, tw("2026-12-16 12:00"))
    assert closed.has_hours and not closed.open_now and closed.next_open_at is None


@pytest.mark.parametrize(
    "bad",
    [
        {"mon": [["9:00", "12:00"]]},  # 不是 HH:MM
        {"mon": [["11:00", "25:00"]]},
        {"mon": [["11:00", "24:30"]]},
        {"mon": [["24:00", "02:00"]]},
        {"mon": [["11:00", "11:00"]]},  # 開始 = 結束
        {"mon": [["11:00", "14:00"], ["13:00", "15:00"]]},  # 重疊
        {"mon": [["18:00", "02:00"]], "tue": [["01:00", "03:00"]]},  # 週一跨午夜的班蓋到週二凌晨的班
        {"sun": [["18:00", "02:00"]], "mon": [["01:00", "03:00"]]},  # 週日跨午夜蓋到週一的班
        {"monday": [["11:00", "14:00"]]},  # 星期名稱不對
        {"mon": [["11:00", "12:00"]] * 5},  # 一天最多 4 段
        {"mon": "11:00-14:00"},
        "11:00-14:00",
    ],
)
def test_validate_rejects_bad_hours(bad):
    with pytest.raises(ValueError):
        validate_hours(bad)


def test_validate_normalizes_and_sorts():
    out = validate_hours({"mon": [["17:00", "20:00"], ["11:00", "14:00"]], "sun": [["18:00", "01:00"]]})
    assert out["mon"] == [["11:00", "14:00"], ["17:00", "20:00"]] and out["tue"] == [] and out["sun"] == [["18:00", "01:00"]]
    assert validate_hours({"sun": [["18:00", "24:00"]], "mon": [["00:00", "02:00"]]})  # 頭尾剛好接上可以


# ---------------------------------------------------------------------------
# 範例資料：34 家店都有營業時間
# ---------------------------------------------------------------------------


def test_every_sample_store_has_valid_hours_and_a_source():
    import seed
    import seed_hours

    names = [s["name"] for s in seed.SAMPLE_STORES]
    assert len(names) == 34 and set(seed_hours.STORE_HOURS) == set(names)
    for name, (hours, verified, source, _note) in seed_hours.STORE_HOURS.items():
        validate_hours(hours)
        assert source.strip(), name
        assert any(hours[d] for d in hours), f"{name} 整週公休？"
    verified_count = sum(1 for v in seed_hours.STORE_HOURS.values() if v[1])
    assert 20 < verified_count < 34  # 有查到的和估計的都有
    sweet = seed_hours.STORE_HOURS["樂甜冰室"][0]  # 使用者給的：11:30–21:30、週日公休
    assert sweet["mon"] == [["11:30", "21:30"]] and sweet["sun"] == [] and sweet["sat"] == [["11:30", "21:30"]]


def stores_by_name(client):
    return {s["name"]: s for s in client.get("/stores").json()}


def test_stores_api_exposes_hours_and_open_state(client, at):
    at("2026-12-16 12:10")  # 週三中午
    lefty = stores_by_name(client)["永康街左撇子"]
    assert lefty["open_now"] is True and lefty["closed_reason"] is None and lefty["has_hours"] is True
    assert lefty["today_ranges"] == [["11:30", "14:00"], ["17:00", "20:00"]]
    assert lefty["opening_hours"]["wed"] == [["11:30", "14:00"], ["17:00", "20:00"]] and lefty["opening_hours"]["sat"] == []
    assert lefty["hours_verified"] is True and lefty["hours_source"].startswith("https://chewmap.com")
    assert lefty["closes_at"].startswith("2026-12-16T06:00")  # 14:00 台灣 = 06:00 UTC
    assert lefty["server_now"].startswith("2026-12-16T04:10")
    at("2026-12-19 10:00")  # 週六：左撇子公休
    lefty = stores_by_name(client)["永康街左撇子"]
    assert lefty["open_now"] is False and lefty["closed_reason"] == "hours" and lefty["today_ranges"] == []
    assert lefty["next_open_at"].startswith("2026-12-21T03:30")  # 週一 11:30 台灣
    assert lefty["is_open"] is True  # 「暫停接單」開關沒動，只是不在營業時間
    detail = client.get(f"/stores/{lefty['id']}").json()
    assert detail["open_now"] is False
    assert lefty["id"] not in [s["id"] for s in client.get("/stores?open_only=true").json()]


# ---------------------------------------------------------------------------
# 下單 409
# ---------------------------------------------------------------------------


def login(client, login_name, password, portal=None):
    r = client.post("/auth/login", json={"login": login_name, "password": password, **({"portal": portal} if portal else {})})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def first_item(client, store_id):
    return next(m for m in client.get(f"/stores/{store_id}/menu").json() if m["is_available"])


def order_count(client, store_id, admin):
    return len(client.get(f"/store/{store_id}/orders?include_done=true", headers=admin).json())


def test_online_order_blocked_when_closed(client, at):
    student = login(client, "0912345678", "demo1234", "student")
    admin = login(client, "admin", "admin123")
    store = stores_by_name(client)["永康街左撇子"]
    item = first_item(client, store["id"])
    body = {"store_id": store["id"], "items": [{"menu_item_id": item["id"], "quantity": 1}]}

    at("2026-12-19 10:00")  # 週六公休
    before = order_count(client, store["id"], admin)
    r = client.post("/orders", json=body, headers=student)
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["code"] == "store_closed" and d["store_id"] == store["id"]
    assert "休息中" in d["message_zh"] and "週一 11:30" in d["message_zh"] and d["message"] == d["message_zh"]
    assert "closed" in d["message_en"] and "Mon 11:30" in d["message_en"]
    assert d["next_open_at"].startswith("2026-12-21T03:30")
    assert order_count(client, store["id"], admin) == before  # 沒有留下訂單

    at("2026-12-16 15:00")  # 午休（今天 17:00 再開）
    d = client.post("/orders", json=body, headers=student).json()["detail"]
    assert "今天 17:00" in d["message_zh"] and "today 17:00" in d["message_en"]

    at("2026-12-16 12:10")  # 營業中就可以
    ok = client.post("/orders", json=body, headers=student)
    assert ok.status_code == 201, ok.text
    assert order_count(client, store["id"], admin) == before + 1


def test_counter_orders_store_bypasses_hours_but_not_pause_and_admin_is_blocked(client, at):
    store = stores_by_name(client)["永康街左撇子"]
    sid = store["id"]
    item = first_item(client, sid)
    body = {"items": [{"menu_item_id": item["id"], "quantity": 1}]}
    owner = login(client, f"store{sid}", "store123", "store")
    admin = login(client, "admin", "admin123")

    at("2026-12-19 10:00")  # 公休日
    assert client.post(f"/store/{sid}/orders", json=body, headers=owner).status_code == 201  # 店家本人的櫃台點餐照收
    r = client.post(f"/store/{sid}/orders", json=body, headers=admin)  # 管理員代點：照營業時間擋
    assert r.status_code == 409 and r.json()["detail"]["code"] == "store_closed"

    assert client.patch(f"/store/{sid}/open", json={"is_open": False}, headers=owner).status_code == 200
    try:
        r = client.post(f"/store/{sid}/orders", json=body, headers=owner)  # 暫停接單：店家自己也不能點
        assert r.status_code == 409 and r.json()["detail"]["code"] == "store_paused"
        assert "暫停接單" in r.json()["detail"]["message_zh"] and "paused" in r.json()["detail"]["message_en"]
        listed = stores_by_name(client)["永康街左撇子"]
        assert listed["open_now"] is False and listed["closed_reason"] == "paused"
    finally:
        client.patch(f"/store/{sid}/open", json={"is_open": True}, headers=owner)


def test_order_whose_ready_time_is_after_closing_is_rejected(client, at):
    student = login(client, "0912345678", "demo1234", "student")
    owner_store = stores_by_name(client)["永康街左撇子"]
    sid = owner_store["id"]
    item = first_item(client, sid)
    body = {"store_id": sid, "items": [{"menu_item_id": item["id"], "quantity": 1}]}
    admin = login(client, "admin", "admin123")

    at("2026-12-16 13:59")  # 14:00 就午休了，一份餐最少要 1 分鐘以上
    before = order_count(client, sid, admin)
    r = client.post("/orders", json=body, headers=student)
    assert r.status_code == 409, r.text
    d = r.json()["detail"]
    assert d["code"] == "pickup_after_close" and "14:00" in d["message_zh"] and "14:00" in d["message_en"]
    assert order_count(client, sid, admin) == before

    owner = login(client, f"store{sid}", "store123", "store")  # 店家櫃台自己的單不擋
    assert client.post(f"/store/{sid}/orders", json={"items": body["items"]}, headers=owner).status_code == 201


# ---------------------------------------------------------------------------
# 店家改自己的營業時間、管理員只能看
# ---------------------------------------------------------------------------


def test_store_edits_own_hours_admin_can_only_view(client, at):
    at("2026-12-16 12:10")
    sid = stores_by_name(client)["阿關麵店"]["id"]
    owner = login(client, f"store{sid}", "store123", "store")
    other = login(client, f"store{sid + 1}", "store123", "store")
    admin = login(client, "admin", "admin123")
    original = client.get(f"/store/{sid}", headers=owner).json()

    view = client.get(f"/store/{sid}", headers=admin).json()  # 管理員可以看
    assert view["opening_hours"] == original["opening_hours"] and view["hours_source"]

    new_hours = {"mon": [["09:00", "12:00"], ["13:00", "15:00"]], "tue": [], "wed": [["00:00", "24:00"]]}
    assert client.put(f"/store/{sid}/hours", json={"opening_hours": new_hours}, headers=admin).status_code == 403
    assert client.put(f"/store/{sid}/hours", json={"opening_hours": new_hours}, headers=other).status_code == 403
    assert client.put(f"/store/{sid}/hours", json={"opening_hours": new_hours}).status_code == 401
    bad = client.put(f"/store/{sid}/hours", json={"opening_hours": {"mon": [["11:00", "14:00"], ["13:00", "15:00"]]}}, headers=owner)
    assert bad.status_code == 422 and "重疊" in bad.json()["detail"]

    try:
        r = client.put(f"/store/{sid}/hours", json={"opening_hours": new_hours, "hours_note": "考試週調整"}, headers=owner)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["opening_hours"]["mon"] == [["09:00", "12:00"], ["13:00", "15:00"]] and body["opening_hours"]["thu"] == []
        assert body["hours_source"] == "店家自行設定" and body["hours_verified"] is True and body["hours_note"] == "考試週調整"
        assert body["open_now"] is True  # 週三 00:00–24:00
        # 學生端立刻看到新的時間
        assert stores_by_name(client)["阿關麵店"]["opening_hours"]["wed"] == [["00:00", "24:00"]]
    finally:
        client.put(f"/store/{sid}/hours", json={"opening_hours": original["opening_hours"], "hours_note": original["hours_note"]}, headers=owner)
    # 清除 = 不限制點餐
    cleared = client.put(f"/store/{sid}/hours", json={"opening_hours": None}, headers=owner).json()
    assert cleared["has_hours"] is False and cleared["open_now"] is True and cleared["opening_hours"] is None
    client.put(f"/store/{sid}/hours", json={"opening_hours": original["opening_hours"]}, headers=owner)


# ---------------------------------------------------------------------------
# 推薦 / AI 不推休息中的店
# ---------------------------------------------------------------------------


def test_recommendations_skip_closed_stores(client, at):
    at("2026-12-19 10:00")  # 週六早上：很多店公休 / 還沒開
    stores = {s["id"]: s for s in client.get("/stores").json()}
    closed_ids = {i for i, s in stores.items() if not s["open_now"]}
    assert closed_ids and len(closed_ids) < len(stores)
    student = login(client, "0912345678", "demo1234", "student")
    for headers in (None, student):
        rows = client.get("/recommendations", **({"headers": headers} if headers else {})).json()["rows"]
        shown = {item["store"]["id"] for row in rows for item in row["items"]}
        assert shown, "週六早上也要有店可以推"
        assert not (shown & closed_ids), f"推薦了休息中的店：{[stores[i]['name'] for i in shown & closed_ids]}"
    ai = client.post("/recommendations/ai", json={"query": "拉麵"}, headers=student)  # 測試環境沒有 key → 規則式備援
    assert ai.status_code == 200
    ai_ids = {p["store"]["id"] for p in ai.json().get("picks", [])}
    assert not (ai_ids & closed_ids)


# ---------------------------------------------------------------------------
# demo 假時鐘
# ---------------------------------------------------------------------------


def test_fake_clock_freeze_ticking_and_format():
    clock.set_fake_now("2026-12-14 12:10", freeze=True)
    try:
        assert local(clock.now()) == "2026-12-14 12:10" and clock.is_fake()
        clock.set_fake_now("2026-12-14T12:10:30", freeze=False)  # 照常流動
        first = clock.local_now()
        assert first.strftime("%Y-%m-%d %H:%M") == "2026-12-14 12:10" and first.second >= 30
        assert clock.now() >= first and clock.now() - first < timedelta(seconds=5)
        with pytest.raises(ValueError):
            clock.set_fake_now("明天中午", freeze=True)
            clock.now()
    finally:
        clock.set_fake_now(DEFAULT_NOW, freeze=True)
    assert clock.parse_fake_now("2026-12-14 12:10") == datetime(2026, 12, 14, 4, 10, tzinfo=timezone.utc)


def test_fake_clock_anchor_keeps_separate_processes_in_sync(monkeypatch):
    import time as _time

    monkeypatch.setenv("QUEUELESS_FAKE_ANCHOR", str(_time.time() - 60))  # demo.py 一分鐘前啟動
    clock.set_fake_now(None)
    monkeypatch.setenv("QUEUELESS_FAKE_NOW", "2026-12-14 12:10")
    monkeypatch.setenv("QUEUELESS_FAKE_FREEZE", "")
    try:
        assert local(clock.now()) == "2026-12-14 12:11"  # 12:10 + 一分鐘（不是又從 12:10 重數）
    finally:
        monkeypatch.undo()
        clock.set_fake_now(DEFAULT_NOW, freeze=True)


def test_models_and_orders_use_the_fake_clock(client, at):
    from app.models import utc_now

    at("2026-12-17 12:10")  # 週四（比範例資料的佇列訂單晚，等待預估才正常）
    assert local(utc_now()) == "2026-12-17 12:10"
    student = login(client, "0912345678", "demo1234", "student")
    store = stores_by_name(client)["永康街左撇子"]
    item = first_item(client, store["id"])
    r = client.post("/orders", json={"store_id": store["id"], "items": [{"menu_item_id": item["id"]}]}, headers=student)
    assert r.status_code == 201, r.text
    assert r.json()["business_date"] == "2026-12-17"


def test_leaderboard_seed_and_endpoint_work_under_a_fake_clock(client, at):
    import seed_leaderboard
    from app.database import engine

    at("2026-12-14 11:00")  # 週一 12:00 換榜之前 → 還是上一週
    first = client.get("/leaderboard?kind=food&limit=10")
    assert first.status_code == 200 and first.json()["entries"]
    at("2026-12-15 12:00")
    assert seed_leaderboard.ensure_week_orders(engine) >= 0  # 這一週沒有示範訂單就補，有了就不重補
    assert seed_leaderboard.ensure_week_orders(engine) == 0
    assert client.get("/leaderboard?kind=drink&limit=10").json()["entries"]


# ---------------------------------------------------------------------------
# 舊資料庫升級
# ---------------------------------------------------------------------------


def run_py(code: str, db_url: str, **env) -> str:
    environ = dict(os.environ, DATABASE_URL=db_url, QUEUELESS_AI="off", PYTHONPATH=str(BACKEND_DIR), **env)
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND_DIR, env=environ, capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-2000:]
    return out.stdout.strip()


def test_old_store_table_gets_hours_columns_and_sample_hours_are_filled():
    with tempfile.TemporaryDirectory() as tmp:
        url = f"sqlite:///{tmp}/old.db"
        run_py("import seed; seed.seed()", url)
        run_py(  # 還原成沒有營業時間的舊版
            "from app.database import engine\n"
            "with engine.begin() as c:\n"
            "    for col in ('opening_hours', 'hours_verified', 'hours_source', 'hours_note'):\n"
            "        c.exec_driver_sql(f'ALTER TABLE store DROP COLUMN {col}')\n",
            url,
        )
        out = run_py(
            "from app.database import create_db_and_tables, engine\n"
            "from sqlalchemy import inspect\n"
            "from sqlmodel import Session, select\n"
            "from app.models import Store\n"
            "create_db_and_tables()\n"
            "cols = {c['name'] for c in inspect(engine).get_columns('store')}\n"
            "with Session(engine) as s:\n"
            "    stores = s.exec(select(Store)).all()\n"
            "    filled = sum(1 for x in stores if x.opening_hours)\n"
            "    total = len(stores)\n"
            "    # 店家自己設定過的不會被蓋掉：把一家改成自訂的，再跑一次升級\n"
            "    first_id = stores[0].id\n"
            "    stores[0].opening_hours = '{\"mon\":[[\"01:00\",\"02:00\"]]}'; stores[0].hours_source = '店家自行設定'; s.add(stores[0]); s.commit()\n"
            "create_db_and_tables()\n"
            "with Session(engine) as s:\n"
            "    first = s.get(Store, first_id)\n"
            "    kept = first.opening_hours == '{\"mon\":[[\"01:00\",\"02:00\"]]}'\n"
            "print({'opening_hours', 'hours_verified', 'hours_source', 'hours_note'} <= cols, total, filled, kept)\n",
            url,
        )
        assert out.splitlines()[-1] == "True 34 34 True"
