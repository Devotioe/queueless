"""過去平均（past_avg_wait_min）與 AI 推薦的回答語言（英文輸入 → 英文回答）。"""

from datetime import timedelta

from sqlmodel import Session, select

from app.database import engine
from app.models import Order, Store, utc_now
from app.services import past_avg_wait_min


def _add_done_orders(store_id: int, durations: list[float], days_ago: float = 1) -> None:
    """替某家店加幾張已做好的訂單：下單 → 做好 花了 durations 分鐘。"""
    with Session(engine) as session:
        base = max((o.pickup_number for o in session.exec(select(Order).where(Order.store_id == store_id)).all()), default=0) + 1000
        for i, minutes in enumerate(durations):
            ready = utc_now() - timedelta(days=days_ago, minutes=i)
            created = ready - timedelta(minutes=minutes)
            session.add(Order(
                store_id=store_id, business_date="2026-12-01", pickup_number=base + i, status="picked_up",
                created_at=created, started_at=created, ready_at=ready, picked_up_at=ready,
            ))
        session.commit()


def test_demo_seed_has_past_average_for_every_store(client):
    stores = client.get("/stores").json()
    assert len(stores) >= 30
    missing = [s["name"] for s in stores if s["past_avg_wait_min"] is None]
    assert missing == [], missing
    for s in stores:
        assert 1 <= s["past_avg_wait_min"] <= 30, s
    detail = client.get(f"/stores/{stores[0]['id']}").json()
    assert detail["past_avg_wait_min"] == stores[0]["past_avg_wait_min"]


def test_past_average_is_mean_of_created_to_ready_and_needs_three_samples():
    with Session(engine) as session:
        store = Store(name="過去平均測試店", category="測試", building="測試")
        session.add(store)
        session.commit()
        session.refresh(store)
        sid = store.id
        assert past_avg_wait_min(session, sid) is None
    _add_done_orders(sid, [4, 6])
    with Session(engine) as session:
        assert past_avg_wait_min(session, sid) is None  # 只有 2 張，資料不足
    _add_done_orders(sid, [8])
    with Session(engine) as session:
        assert past_avg_wait_min(session, sid) == 6  # (4 + 6 + 8) / 3
    # 超過 30 天的、超過 3 小時的異常值都不算
    _add_done_orders(sid, [60, 60, 60], days_ago=40)
    _add_done_orders(sid, [200])
    with Session(engine) as session:
        assert past_avg_wait_min(session, sid) == 6


def test_detect_query_language():
    from app.ai_recommend import detect_query_language, reply_language

    assert detect_query_language("ramen") == "en"
    assert detect_query_language("Something cheap under 100, no queue") == "en"
    assert detect_query_language("I want 拉麵 noodles please") == "en"
    assert detect_query_language("拉麵") == "zh-TW"
    assert detect_query_language("想吃熱的、100 塊以內") == "zh-TW"
    assert detect_query_language("ramen 不要排隊") == "zh-TW"
    assert detect_query_language("100") is None
    assert detect_query_language("") is None
    assert detect_query_language(None) is None
    # 沒有輸入文字 → 照畫面語言
    assert reply_language(None, "en") == "en"
    assert reply_language(None, None) == "zh-TW"
    # 有輸入文字 → 照輸入文字的語言，不管畫面語言
    assert reply_language("ramen please", "zh-TW") == "en"
    assert reply_language("拉麵", "en") == "zh-TW"


def test_ai_fallback_reports_reply_language(client):
    # 測試環境 QUEUELESS_AI=off → 規則式 fallback，也要回報回答語言，前端才能用同一種語言顯示
    en = client.post("/recommendations/ai", json={"query": "ramen, no queue", "lang": "zh-TW"}).json()
    assert en["ai_used"] is False and en["reply_lang"] == "en"
    assert "matches" in (en["summary"] or "") or all(p["ai_reason"] is None for p in en["picks"])
    zh = client.post("/recommendations/ai", json={"query": "拉麵", "lang": "en"}).json()
    assert zh["reply_lang"] == "zh-TW"
    default = client.post("/recommendations/ai", json={"lang": "en"}).json()
    assert default["reply_lang"] == "en"


def test_ai_prompt_asks_for_english_when_query_is_english(client, monkeypatch):
    from app import ai_recommend

    seen = []

    def fake_call(payload):
        seen.append(payload)
        ids = [c["id"] for c in payload["candidates"] if c.get("is_open", True)][:2]
        return {"content": {"summary": "Here are two quick options.", "picks": [{"store_id": i, "reason": "Short wait right now."} for i in ids]}, "model": "fake"}

    monkeypatch.setenv("QUEUELESS_AI", "on")
    monkeypatch.setattr(ai_recommend, "api_key", lambda: "test-key-not-real")
    monkeypatch.setattr(ai_recommend, "call_openai", fake_call)
    r = client.post("/recommendations/ai", json={"query": "something warm and cheap", "lang": "zh-TW"}).json()
    assert r["reply_lang"] == "en"
    assert seen and seen[-1]["now"]["reply_language"] == "English"
    assert "English" in seen[-1]["now"]["language_rule"]
    assert r["ai_used"] is True and r["summary"] == "Here are two quick options."

    r = client.post("/recommendations/ai", json={"query": "想吃熱的便宜的", "lang": "en"}).json()
    assert r["reply_lang"] == "zh-TW"
    assert seen[-1]["now"]["reply_language"] == "繁體中文"
