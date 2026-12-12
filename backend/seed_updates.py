"""
seed_updates.py —— 讓 --keep-data 的舊資料庫也拿到後來新增的範例店家與 Google 星等快照。

後端每次啟動都會呼叫 apply_seed_updates()：
  1. 範例店家（seed.SAMPLE_STORES）裡，資料庫還沒有「同名」店家的，就補上這家店、菜單和今天的示範佇列訂單，
     並建立它的店家帳號 store<id>。已經存在的店家完全不動（店家 / 管理員改過的資料不會被蓋掉）。
  2. 店家還沒有 rating 的，填入 seed.GOOGLE_RATINGS 的星等快照。
  3. 還沒有營業時間資料的範例店家，填入 seed_hours.STORE_HOURS（店家自己改過的不動）。
  4. 順便修正少數舊資料：學姊廚房的位置說明（舊 seed 寫「藝文中心 4 樓」，現在是「藝文中心 水岸電梯旁」）。
資料表欄位由 app/database.py 補上。
"""

from sqlmodel import Session, select

import seed_hours

from app.models import Account, MenuItem, OrderStatus, PointEntry, Role, Store, utc_now


def apply_seed_updates(engine) -> None:
    import seed  # backend/ 在 sys.path 上（uvicorn 從 backend/ 啟動、seed.py 也在這裡）
    from app.demo_accounts import STORE_PASSWORD, store_login
    from app.auth import hash_password

    added: list[str] = []
    with Session(engine) as session:
        stores = session.exec(select(Store)).all()
        if not stores:
            return  # 空資料庫交給 seed.py
        by_name = {s.name: s for s in stores}
        now = utc_now()
        for sample in seed.SAMPLE_STORES:
            if sample["name"] in by_name:
                continue
            data = dict(sample)
            menu = data.pop("menu")
            queue = data.pop("queue")
            if store_rating := seed.GOOGLE_RATINGS.get(data["name"]):
                data["rating"], data["rating_count"], data["ratings_as_of"] = *store_rating, seed.RATINGS_AS_OF
            data.update(seed.hours_fields(data["name"]))
            store = Store(**data)
            store.menu_items = [
                MenuItem(name=n, price=p, unit_cost=seed.demo_cost(store.name, n, p),
                         default_prep_minutes=seed.demo_prep(store, n))
                for n, p in menu
            ]
            session.add(store)
            session.flush()
            orders, feedbacks = seed.build_orders(store, queue, now)
            session.add_all(orders)
            session.flush()
            done_orders = [o for o in orders if o.status == OrderStatus.picked_up]
            for order in done_orders:
                if order.phone:
                    session.add(PointEntry(phone=order.phone, delta=_points_per_order(), reason="order_completed",
                                           order_id=order.id, created_at=order.picked_up_at))
            for fb, order in zip(feedbacks, reversed(done_orders)):
                fb.order_id = order.id
                session.add(fb)
            if session.exec(select(Account).where(Account.login == store_login(store.id))).first() is None:
                session.add(Account(role=Role.store, login=store_login(store.id), display_name=store.name[:30],
                                    password_hash=hash_password(STORE_PASSWORD), store_id=store.id))
            by_name[store.name] = store
            added.append(store.name)

        rated = 0
        for name, (rating, count) in seed.GOOGLE_RATINGS.items():
            store = by_name.get(name)
            if store is not None and store.rating is None:
                store.rating, store.rating_count, store.ratings_as_of = rating, count, seed.RATINGS_AS_OF
                session.add(store)
                rated += 1

        # 4. 還沒有營業時間資料的範例店家，填入 seed_hours.py 的研究結果（店家自己設定過的不會被蓋掉）
        hours_filled = 0
        for name in seed_hours.STORE_HOURS:
            store = by_name.get(name)
            if store is not None and not store.opening_hours and not store.hours_source:
                for key, value in seed.hours_fields(name).items():
                    setattr(store, key, value)
                session.add(store)
                hours_filled += 1

        sister = by_name.get("學姊廚房")
        if sister is not None and sister.building == "藝文中心 4 樓":
            sister.building = "藝文中心 水岸電梯旁"
            session.add(sister)
        session.commit()
    if added:
        print(f"已補上 {len(added)} 家新的範例店家：{'、'.join(added)}")
    if rated:
        print(f"已填入 {rated} 家店的 Google 星等快照")
    if hours_filled:
        print(f"已填入 {hours_filled} 家店的營業時間")


def _points_per_order() -> int:
    from app import config
    return config.POINTS_PER_ORDER
