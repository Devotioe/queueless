"""
seed_hours.py —— 34 家範例店家的每週營業時間（2026-12-12 研究，目前是 115 學年度第 1 學期，寒暑假另計）。

格式見 app/hours.py。每家店記錄：
  hours     每週營業時間（mon..sun；一天可有多段；公休 = 沒寫那天）
  verified  True = 有官方公告 / 店家自己的訂餐頁 / 至少一個「店名 + 地址都對得上」的第三方店家頁；
            False = 估計值（找不到可靠來源，或來源互相矛盾，demo 用）
  source    來源網址（或估計的理由）
  note      備註（來源互相矛盾時，說明用了哪一個）

⚠️ 營業時間常常臨時變動（連假、考試週、寒暑假），這裡只是「研究當下的公開資料」，
   店家可以在店家端「營業時間」頁自己改成正確的；管理員只能看。
"""

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKDAYS = DAYS[:5]


def week(spec: dict[tuple[str, ...] | str, list[tuple[str, str]]]) -> dict[str, list[list[str]]]:
    """week({WEEKDAYS: [("11:00","14:00")], "sat": [...]}) → 完整一週（沒寫到的天 = 公休）。"""
    out: dict[str, list[list[str]]] = {d: [] for d in DAYS}
    for days, ranges in spec.items():
        for d in ([days] if isinstance(days, str) else days):
            out[d] = [list(r) for r in ranges]
    return out


def daily(*ranges: tuple[str, str], closed: tuple[str, ...] = ()) -> dict[str, list[list[str]]]:
    return week({tuple(d for d in DAYS if d not in closed): list(ranges)})


NCCU_1151 = "https://nccuga.nccu.edu.tw/zh/%E8%A8%8A%E6%81%AF%E5%85%AC%E5%91%8A_/%E4%BA%8B%E5%8B%99%E7%B5%84/5805-%E6%9C%AC%E6%A0%A1%E9%A4%90%E5%BB%B3%E3%80%81%E5%95%86%E5%BA%97%E7%87%9F%E6%A5%AD%E6%99%82%E9%96%93%E5%85%AC%E5%91%8A-115%E5%AD%B8%E5%B9%B4%E5%BA%A6%E7%AC%AC%E4%B8%80%E5%AD%B8%E6%9C%9F"
NCCU_SRC = f"政大總務處「115 學年度第一學期本校餐廳、商店營業時間」{NCCU_1151}"

# 店名 → (hours, verified, source, note)
STORE_HOURS: dict[str, tuple[dict, bool, str, str]] = {
    # ---- 1–19：校內商家與政大周邊 ----
    "允浩自助餐": (
        week({WEEKDAYS: [("10:30", "19:00")], "sat": [("10:30", "13:00")]}), True, NCCU_SRC,
        "官網同一列的英文欄寫週一至週五 11:00–20:00，這裡用中文欄 10:30–19:00",
    ),
    "阿關麵店": (
        week({WEEKDAYS: [("10:30", "14:00"), ("16:30", "19:20")]}), True, NCCU_SRC, "週六、週日公休",
    ),
    "學姊廚房": (
        week({WEEKDAYS: [("10:00", "17:00")]}), True, NCCU_SRC,
        "其他時段（含週末）採預約制，不開放現場 / 線上點餐；官網英文欄寫 Tue–Sat，這裡用中文欄週一至週五",
    ),
    "牽牽手早午餐": (
        daily(("07:00", "15:00"), closed=("sat",)), True, NCCU_SRC, "週六公休",
    ),
    "得正#台北政大計劃": (
        daily(("11:00", "19:00")), False,
        "https://sipspot.wisplu.com.tw/%E8%87%BA%E5%8C%97%E5%B8%82/%E6%96%87%E5%B1%B1%E5%8D%80/%E5%BE%97%E6%AD%A3/ （估計）",
        "第三方資料互相矛盾：SipSpot 11:00–19:00、查菜單 11:00–20:00、Uber Eats 週五 11:00–18:30；取 11:00–19:00",
    ),
    "大隻佬食堂": (
        daily(("11:00", "23:00")), True,
        "https://exa.ai/library/place/mth2cd1xqf9 、 https://www.newtaipei.io/must-eat/cm （Google 地圖資料）",
        "⚠️ 商業登記有一筆舊公司「停業中」、Uber Eats 2026-08-13 起停止營業；新的「政大店有限公司」登記為營業中。請確認這家店現在還有開",
    ),
    "八方雲集 政大店": (
        daily(("11:00", "19:30")), True, "https://exa.ai/library/places?ids=d0r60w3v2fs （Google 地圖資料）",
        "Uber Eats 週二到 19:00，其他天到 19:40",
    ),
    "胖子炸雞": (
        week({("mon", "tue", "wed", "thu"): [("14:00", "23:00")], ("sat", "sun"): [("11:00", "21:00")]}), True, NCCU_SRC,
        "週五公休（示範資料裡這家店另外設成「暫停接單」，用來示範休息中）",
    ),
    "政大原汁牛肉麵": (
        daily(("11:00", "21:00")), False,
        "估計：找不到公開營業時間；店家徵才啟事的班表是 10:00–21:30（https://www.chickpt.com.tw/job-qr3mAMXbqm7P）",
        "",
    ),
    "八哥重慶酸辣粉 政大店": (
        week({("mon", "tue", "wed", "thu", "fri", "sat"): [("11:00", "14:30"), ("16:30", "20:30")]}), False,
        "https://autoreserve.com/zh-hk/restaurants/zNruSCRpENsbh1QP9XpN （估計）",
        "來源矛盾：autoreserve 寫週日 11:00–20:30、2021 年討論串寫 11:00–20:00（14:30–16:30 休息）週日公休；這裡取週一至週六",
    ),
    "給力盒子-政大店": (
        week({WEEKDAYS: [("10:30", "14:00"), ("16:00", "19:00")]}), True, NCCU_SRC, "週六、週日公休",
    ),
    "雞肉本家 政大店": (
        daily(("11:00", "20:30")), True, "https://exa.ai/library/place/ph1rlb2p3hh （Google 地圖資料）", "",
    ),
    "阿里郎韓國小吃": (
        daily(("11:00", "14:00"), ("17:00", "20:00")), False,
        "https://autoreserve.com/zh-tw/restaurants/Rww2TykF276yAaDp3WfT 、 https://findinglina.com/a-li-lang/",
        "晚市結束時間來源矛盾（20:00 vs 21:00），部落格說約 19:00 後就不收客；取較早的 20:00",
    ),
    "花漾夯夯鍋-政大店": (
        week({("mon", "sun"): [("11:30", "22:00")], ("tue", "wed", "thu", "fri", "sat"): [("11:30", "22:30")]}), True,
        "https://exa.ai/library/place/t7snswmmwyj 、 https://playtw.i7tou.com/taipei-hua-yang-hang-hang-hot-pot-zhengda-store/",
        "部落格寫 11:30–15:00、16:00–22:30（以現場公告為準）；這裡用 Google 地圖的連續營業",
    ),
    "喜記港式燒臘": (
        week({WEEKDAYS: [("11:00", "14:00"), ("16:30", "19:30")]}), True,
        "https://fooday.app/zh-TW/spots/ZoegmX4mo5hkETLnt75Wcz 、 https://exa.ai/library/place/gdgq9x4j7kx",
        "週六、週日公休",
    ),
    "永康街左撇子": (
        week({WEEKDAYS: [("11:30", "14:00"), ("17:00", "20:00")]}), True,
        "https://chewmap.com/restaurants/restaurant-28750-3037d22e", "週六、週日公休",
    ),
    "原丼力": (
        week({WEEKDAYS: [("11:00", "14:00"), ("16:30", "20:00")]}), True,
        "https://www.iwans.tw/post/55713.html 、 https://exa.ai/library/place/5hg6269z96d", "週六、週日公休；Uber Eats 晚市只到 19:30",
    ),
    "徐師傅海鮮什錦麵": (
        week({("mon", "tue", "wed", "thu", "fri", "sat"): [("11:00", "14:00"), ("17:00", "20:00")]}), False,
        "估計：找不到公開的營業時間（demo 用值）", "",
    ),
    "尚欣早午餐·宵夜": (
        week({("mon", "tue", "wed", "thu", "fri"): [("08:00", "14:00"), ("17:30", "01:00")],
              "sat": [("08:00", "14:30"), ("17:30", "01:00")]}), False,
        "https://exa.ai/library/place/nk48f8qtj55 （Google：週一至五 08:00–14:00、週六 08:00–14:30、週日休）、 https://www.ptt.cc/bbs/Food/M.1703427388.A.D47.html （2023：07:00–14:00、17:30–01:00）",
        "宵夜時段（跨午夜到 01:00）只有 2023 年的資料，Google 只列早午餐；所以標為估計",
    ),
    # ---- 20–31：指南路 / 萬壽路 ----
    "楽坡": (
        week({("mon", "tue", "wed", "thu", "fri", "sat"): [("10:30", "19:30")]}), True,
        "https://shop.ichefpos.com/store/Bi62kM6N/information （店家自己的線上訂餐頁）", "週日公休",
    ),
    "素還真": (
        daily(("10:30", "20:30")), True,
        "https://exa.ai/library/place/kk32cfcws5m 、 https://vegemap.merit-times.com/restaurant_detail/%E7%B4%A0%E9%82%84%E7%9C%9F", "無公休日",
    ),
    "龍角": (
        week({WEEKDAYS: [("11:00", "22:00")], ("sat", "sun"): [("12:00", "20:00")]}), True,
        "https://food.gotoformosa.com/u9VPl2 、 https://tpe.twagoda.com/entry/107611928.html", "你訂點餐頁寫 11:00–20:30，其他來源較一致，取 11:00–22:00 / 週末 12:00–20:00",
    ),
    "麥當勞": (
        daily(("06:00", "24:00")), True,
        "https://mapdoor.com/tw/nt/new-taipei/mcdonalds/%E5%8F%B0%E5%8C%97%E5%B8%82%E6%96%87%E5%B1%B1%E5%8D%80%E6%8C%87%E5%8D%97%E8%B7%AF2%E6%AE%B567%E8%99%9F1%E6%A8%93 、 https://guide.easytravel.com.tw/scenic/20824",
        "06:00–24:00（外送平台 23:30 截單）",
    ),
    "Come See Pizza": (
        daily(("11:30", "20:30")), True, "https://fooday.app/en/spots/MPg9NZiu9zb9s8RNTGvLuh 、 Uber Eats 店頁", "",
    ),
    "小確幸": (
        week({("mon", "tue", "wed", "thu", "fri", "sat"): [("11:00", "14:00"), ("17:00", "20:00")]}), True,
        "https://www.gomaji.com/store/185905/pid/349037 、 https://footinder.com.tw/%E5%8F%B0%E5%8C%97%E5%B8%82%E6%96%87%E5%B1%B1%E5%8D%80/9450/", "週日公休",
    ),
    "50嵐": (
        daily(("12:00", "21:00")), True,
        "https://order.nidin.shop/menu/1591 （你訂訂餐頁）、 https://info.gotoformosa.com/173735016", "Uber Eats 寫 11:00 開始，取較晚的 12:00（寧可少接單）",
    ),
    "小木屋鬆餅": (
        daily(("10:30", "20:00")), True,
        "https://travel.yam.com/place/2149 、 https://autoreserve.com/zh-tw/restaurants/cZWAF8JLhxh3rnnikd4k", "資料是 2023 年的，建議再確認",
    ),
    "明池豆花": (
        daily(("11:30", "22:30")), False,
        "https://www.foodpanda.com.tw/restaurant/dy5s/ming-chi-dou-hua-tai-bei-zheng-da-dian 、 https://fooday.app/zh-TW/spots/5tD6EacGAParExVETkj9ze 、 https://info.gotoformosa.com/178045640",
        "來源矛盾：foodpanda / Uber Eats 到 22:30、愛食記到 22:30~23:00、gotoformosa 週日到 22:00、Fooday 到 23:00；取 22:30",
    ),
    "米樂": (
        week({WEEKDAYS: [("06:30", "15:00")], "sat": [("06:30", "14:00")]}), False,
        "估計：同名「米樂早餐店」（試院路）的 Google 資料 https://goodeat.tw/food/millerbreakfast/ ；找不到萬壽路 5 號這家的公開時間",
        "",
    ),
    "展弟拉麵店": (
        week({("sun", "mon", "tue", "wed", "thu", "fri"): [("11:00", "14:00"), ("17:00", "20:00")]}), True,
        "https://www.ubereats.com/tw/store/%E5%B1%95%E5%BC%9F%E6%97%A5%E5%BC%8F%E6%8B%89%E9%BA%B5-%E5%92%96%E5%93%A9%E9%A3%AF/MUDBuhuyWTC2DZJL4LMZbw 、 https://www.popdaily.com.tw/forum/food/1128060", "週六公休",
    ),
    "鬼匠拉麵": (
        week({"mon": [("17:00", "20:30")], ("tue", "wed", "thu", "fri", "sat"): [("11:00", "14:00"), ("17:00", "20:30")]}), True,
        "https://menmap.shunzz.com/s/0x3442aa7bcf28fedf:0x8dfcdc597a874780 （Google 地圖資料）、 https://autoreserve.com/en/restaurants/YREqCaiceQxoFR9LDa1F", "週一只有晚市、週日公休",
    ),
    # ---- 32–33：達賢圖書館 1 樓 ----
    "小尚品精制火鍋": (daily(("11:00", "21:00")), True, NCCU_SRC, ""),
    "小廢墟咖啡館": (daily(("10:00", "18:00")), True, NCCU_SRC, ""),
    # ---- 34 ----
    "樂甜冰室": (
        daily(("11:30", "21:30"), closed=("sun",)), True, "店家貼文（由使用者提供）", "週日公休、只收現金",
    ),
}


def hours_fields(store_name: str) -> dict:
    """Store 的營業時間欄位（opening_hours 是 JSON 字串）；沒有這家店的資料就回傳空 dict（= 不限制）。"""
    from app.hours import dump_hours

    entry = STORE_HOURS.get(store_name)
    if entry is None:
        return {}
    hours, verified, source, note = entry
    return {"opening_hours": dump_hours(hours), "hours_verified": verified, "hours_source": source, "hours_note": note}
