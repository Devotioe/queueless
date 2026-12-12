"""
seed.py —— 放一些範例資料（店家、菜單、訂單、取餐後回饋）到資料庫，方便開發測試。

執行方式（在 backend/ 資料夾裡、啟用 venv 之後）：
    python seed.py
⚠️ 會先「清空」所有資料再重新建立，不要在正式環境跑！
（座標取自 OpenStreetMap 的店家節點或門牌節點，安九食堂／集英樓用該建築，學姊廚房用其地圖地點，小數第 5 位。）

【店名】以下店名與位置對應政大校內／指南路一帶真實商家，方便課堂 demo 辨識。
菜單品項盡量依公開菜單或官方資料；部分價格找不到現場最新價，會在註解標「示範價」。
訂單、回饋、等待人數都是 demo 虛構資料，不是真實排隊狀況。

【新設計】系統預估等待 = 還沒做好的每一張單（線上 + 櫃台）的品項製餐時間 × 份數加總，所以範例資料直接放訂單：
  🟢 綠：學姊廚房（0 張，不用等）、牽牽手早午餐、得正#台北政大計劃、大隻佬食堂、
        八哥重慶酸辣粉 政大店、給力盒子-政大店、雞肉本家 政大店、花漾夯夯鍋-政大店、喜記港式燒臘、
        原丼力、徐師傅海鮮什錦麵、尚欣早午餐·宵夜
        楽坡、素還真、龍角、小確幸、50嵐、小木屋鬆餅、明池豆花、米樂、小廢墟咖啡館、樂甜冰室
  🟡 黃：允浩自助餐、八方雲集 政大店、政大原汁牛肉麵、阿里郎韓國小吃、
        麥當勞、Come See Pizza、展弟拉麵店、小尚品精制火鍋
  🔴 紅：阿關麵店、永康街左撇子、鬼匠拉麵
  ⏸ 休息中：胖子炸雞（示範「暫停接單」）
  共 34 家：綠 22、黃 8、紅 3、休息中 1。
（再新增 14 家，一樣加在最後、不影響前面的 id：指南路一帶的 楽坡、素還真、龍角、麥當勞、Come See Pizza、小確幸、
  50嵐、小木屋鬆餅、明池豆花、米樂、展弟拉麵店、鬼匠拉麵，以及達賢圖書館 1 樓的 小尚品精制火鍋、小廢墟咖啡館。
  之後再加入 樂甜冰室（萬壽路3號，id 34）。每家店的 Google 地圖星等快照見下方 GOOGLE_RATINGS。）
（石鍋軒 政大店已歇業，已從範例資料移除；新增 阿里郎韓國小吃、花漾夯夯鍋-政大店、喜記港式燒臘、
  永康街左撇子、原丼力、徐師傅海鮮什錦麵、尚欣早午餐·宵夜，全部加在最後，所以前面店家的 id 不變，
  大隻佬食堂仍是 id=6。）
每家店也有幾張今天稍早已取餐的訂單（讓號碼從 1 開始往上排、也提供「實際製作時間」），
部分店家附上取餐後回饋（比預估早 / 晚幾分鐘），店家端會看到準確度統計。
這些佇列訂單會掛在虛構的其他顧客名下；課堂 demo 學生「陳小美 / 0912345678」
不會有任何種子訂單或點數，重新 seed 後學生端是空的，點數從 0 開始。
大隻佬食堂的歷史報表訂單不留姓名和手機（匿名）。

【報表 demo】各品項都有「示範成本」（約售價的 38–50%）；大隻佬食堂的「紅油抄手」故意不設成本，
用來示範「未設定成本」的提示。大隻佬食堂另外有從去年 1 月到昨天的歷史已取餐訂單（亂數但固定種子），
今天也有稍早時段的訂單，所以「今天 / 本月 / 本年」報表一開始就有資料（只有重新 seed 才會產生）。

課堂 demo 預設店家是 id=6「大隻佬食堂」：
  http://localhost:5761/?store=6#board  與  #calling
"""

import random
from datetime import date, datetime, timedelta

from sqlmodel import Session, SQLModel

from app.database import create_db_and_tables, engine
from app import config
from app.models import (
    MenuItem, Order, OrderFeedback, OrderItem, OrderSource, OrderStatus, PointEntry, Store, utc_now,
)
from app.services import BUSINESS_TZ, business_date
from seed_hours import hours_fields
from app.demo_accounts import (
    ADMIN_LOGIN, ADMIN_PASSWORD, DEMO_STUDENT_PASSWORD, STORE_PASSWORD, create_demo_accounts,
)

# 店名、位置為政大周邊真實商家；菜單盡量依公開資料，標「示範價」者僅供 demo。
# queue = (今天已取餐, 可取餐, 製作中, 已下單, [取餐後回饋：早(-)/晚(+)幾分鐘])
SAMPLE_STORES = [
    {
        "name": "允浩自助餐", "category": "便當", "tags": "自助餐,便宜,大碗",
        "building": "安九食堂 A 區", "latitude": 24.97961, "longitude": 121.57135,
        "description": "自強九舍安九食堂 A 區，自助餐（Dish Bar）", "avg_prep_minutes": 2,
        # 自助餐多為現場夾菜；下列為示範用的常見品項與價格
        "menu": [("自助餐一份", 90), ("雞腿便當", 110), ("排骨便當", 105), ("白飯加大", 10)],
        "queue": (5, 1, 2, 4, []),  # 6 張還沒做好 × 2 分 = 12 分 → 🟡
    },
    {
        "name": "阿關麵店", "category": "麵", "tags": "麵食,小菜",
        "building": "集英樓 1 樓", "latitude": 24.98728, "longitude": 121.57430,
        "description": "集英樓 1 樓麵店（Noodle Dishes）", "avg_prep_minutes": 4,
        # 未找到完整公開價目，品項與價格為示範
        "menu": [("牛肉麵", 130), ("麻醬乾麵", 60), ("餛飩湯麵", 70), ("燙青菜", 35)],
        "queue": (6, 2, 2, 5, [3, 2, 4, 2]),  # 7 張 × 4 分 = 28 分 → 🔴
    },
    {
        "name": "學姊廚房", "category": "簡餐", "tags": "簡餐,融合料理",
        "building": "藝文中心 水岸電梯旁", "latitude": 24.98179, "longitude": 121.57231,
        "description": "藝文中心水岸電梯旁（Vixay & Partners’ Fusion Kitchen）", "avg_prep_minutes": 3,
        # 校訊曾介紹打拋豬、風味雞塊等套餐；價格為示範
        "menu": [("打拋豬飯", 140), ("風味雞塊餐", 130), ("蔬食簡餐", 120)],
        "queue": (1, 0, 0, 0, []),  # 0 張 → 不用等 🟢
    },
    {
        "name": "牽牽手早午餐", "category": "早午餐", "tags": "早午餐,蛋餅,漢堡",
        "building": "安九食堂 F 區", "latitude": 24.97961, "longitude": 121.57135,
        "description": "自強九舍安九食堂 F 區（Meal & Baking）", "avg_prep_minutes": 3,
        # 未找到完整公開價目，品項與價格為示範
        "menu": [("起司豬排堡", 70), ("鮪魚蛋餅", 45), ("火腿蛋吐司", 50)],
        "queue": (4, 1, 1, 0, []),  # 1 張 × 3 分 = 3 分 → 🟢
    },
    {
        "name": "得正#台北政大計劃", "category": "飲料", "tags": "手搖,茶飲,烏龍",
        "building": "指南路二段65號1樓", "latitude": 24.98789, "longitude": 121.57472,
        "description": "得正 OOLONG TEA PROJECT 台北政大計劃", "avg_prep_minutes": 2,
        # 2026 公開菜單中杯價
        "menu": [("珍珠奶茶", 50), ("春烏龍", 30), ("焙烏龍鮮奶", 50), ("檸檬春烏龍", 45)],
        "queue": (4, 0, 1, 1, []),  # 2 張 × 2 分 = 4 分 → 🟢
    },
    {
        # demo 預設店家（id=6）：?store=6#board / #calling
        "name": "大隻佬食堂", "category": "麵", "tags": "牛肉麵,麵食,便當",
        "building": "指南路二段46號", "latitude": 24.98765, "longitude": 121.57522,
        "description": "牛肉麵、蔥燒雞腿麵、紅燒牛肉飯", "avg_prep_minutes": 2,
        # 品項來自 Uber Eats 菜單；牛肉麵 130 元見公開整理，其餘為示範價
        "menu": [("牛肉麵", 130), ("半筋半肉牛肉麵", 150), ("蔥燒雞腿乾麵", 130), ("紅燒牛肉飯", 140), ("紅油抄手", 70)],
        "queue": (5, 1, 1, 3, [0, -1, 0, 1]),  # 4 張 × 2 分 = 8 分 → 🟢；回饋顯示預估很準（demo 時多 1 張就會變黃）
    },
    {
        "name": "八方雲集 政大店", "category": "水餃", "tags": "水餃,鍋貼,酸辣湯",
        "building": "指南路二段47號", "latitude": 24.98797, "longitude": 121.57432,
        "description": "八方雲集鍋貼水餃專賣店 政大店", "avg_prep_minutes": 3,
        # 2026 北部菜單：鍋貼／水餃 7 元（10 顆 70）、酸辣湯餃 90、酸辣湯 35
        "menu": [("招牌鍋貼（10 顆）", 70), ("招牌水餃（10 顆）", 70), ("韭菜水餃（10 顆）", 70), ("酸辣湯餃", 90), ("酸辣湯", 35)],
        "queue": (4, 1, 1, 3, [-2, -3, -2]),  # 4 張 × 3 分 = 12 分 → 🟡
    },
    {
        # ⏸ 休息中：示範「暫停接單」的店家（is_open=False），學生端會顯示休息中
        "name": "胖子炸雞", "category": "炸物", "tags": "炸雞,宵夜",
        "building": "安九食堂 D 區", "latitude": 24.97961, "longitude": 121.57135,
        "description": "自強九舍安九食堂 D 區（Fried Chicken）；實際多為下午／晚上營業，demo 設為休息中",
        "avg_prep_minutes": 4, "is_open": False,
        # 未找到完整公開價目，品項與價格為示範
        "menu": [("炸雞（一份）", 90), ("雞排", 80), ("雞翅（2 支）", 50)],
        "queue": (0, 0, 0, 0, []),
    },
    {
        "name": "政大原汁牛肉麵", "category": "麵", "tags": "牛肉麵,原汁",
        "building": "指南路二段59號1樓", "latitude": 24.98793, "longitude": 121.57454,
        "description": "登記商號：知芯小吃店", "avg_prep_minutes": 4,
        # 未找到公開菜單，品項與價格為示範
        "menu": [("原汁牛肉麵", 150), ("清燉牛肉麵", 150), ("牛肉湯", 90), ("滷蛋", 15), ("燙青菜", 35)],
        "queue": (4, 1, 1, 2, [2, 1, 2]),  # 4 張 × 4 分 = 16 分 → 🟡
    },
    {
        "name": "八哥重慶酸辣粉 政大店", "category": "小吃", "tags": "酸辣粉,重慶,辣",
        "building": "指南路二段89號", "latitude": 24.98785, "longitude": 121.57531,
        "description": "重慶酸辣粉、酸辣拉麵（商號巴滔小吃店）", "avg_prep_minutes": 3,
        # 舊址菜單結構（配料＋紅薯粉／拉麵，可調酸辣）；價格為示範
        "menu": [("牛肉綜合酸辣粉", 110), ("豬肉綜合酸辣粉", 100), ("肥腸酸辣粉", 115), ("紅油抄手", 70)],
        "queue": (3, 0, 1, 1, []),  # 2 張 × 3 分 = 6 分 → 🟢
    },
    {
        "name": "給力盒子-政大店", "category": "便當", "tags": "健康餐盒,便當",
        "building": "集英樓 1 樓", "latitude": 24.98728, "longitude": 121.57430,
        "description": "Get Power Healthy Boxed Meal，集英樓 1 樓", "avg_prep_minutes": 3,
        # 品項參考連鎖店公開餐盒名稱；政大店現場價未確認，下列為示範價
        "menu": [("南加州烤雞腿餐盒", 160), ("義式烤雞腿餐盒", 160), ("舒肥雞胸餐盒", 150), ("蔬食餐盒", 140)],
        "queue": (3, 1, 1, 1, []),  # 3 張 × 3 分 = 9 分 → 🟢
    },
    {
        "name": "雞肉本家 政大店", "category": "便當", "tags": "雞肉飯,獅子頭,便當",
        "building": "指南路二段81號", "latitude": 24.98784, "longitude": 121.57509,
        "description": "雞肉飯專賣（政大店）", "avg_prep_minutes": 3,
        # 政大店 Dcard／分店食記：好吃雞肉飯約 120；其餘為示範價
        "menu": [("好吃雞肉飯", 120), ("紅燒獅子頭飯", 120), ("獅子頭雞肉飯", 150), ("雙份雞肉飯", 180)],
        "queue": (4, 1, 0, 2, [0, -1, 0]),  # 3 張 × 3 分 = 9 分 → 🟢
    },
    # ---- 以下為新增店家（加在最後，不影響前面店家的 id）----
    {
        "name": "阿里郎韓國小吃", "category": "韓式", "tags": "韓式,家常菜,小菜",
        "building": "指南路二段31號", "latitude": 24.98809, "longitude": 121.57386,
        "description": "政大門口前、近新光路／指南路口的韓籍老闆娘韓國家常菜，附小菜；只有一位廚師，尖峰要等比較久",
        "avg_prep_minutes": 4,
        # 食記：辣排骨湯飯 130、烤肉蓋飯（烤肉飯）150；蝦仁豆腐、甜辣五花肉價格為示範價
        "menu": [("烤肉蓋飯", 150), ("辣排骨湯飯", 130), ("蝦仁豆腐", 180), ("甜辣五花肉", 180)],
        "queue": (4, 1, 1, 2, []),  # 3 張還沒做好 → 🟡
    },
    {
        "name": "花漾夯夯鍋-政大店", "category": "火鍋", "tags": "火鍋,吃到飽,自助吧",
        "building": "指南路二段153號", "latitude": 24.98741, "longitude": 121.57732,
        "description": "政大正門斜對面，野菜自助吧與火鍋吃到飽", "avg_prep_minutes": 3,
        # 食記／菜單整理：個人鍋平日午餐 249 起、好肉飽 399；至尊飽各來源 499～559 不一，列為示範價
        "menu": [("個人鍋（平日午餐）", 249), ("好肉飽（吃到飽）", 399), ("至尊飽（吃到飽）", 559)],
        "queue": (3, 0, 1, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "喜記港式燒臘", "category": "燒臘", "tags": "港式,燒臘,便當",
        "building": "指南路二段131號", "latitude": 24.98751, "longitude": 121.57685,
        "description": "政大側門對面的港式燒臘飯，附時蔬、豆乾與半顆滷蛋", "avg_prep_minutes": 2,
        # 品項依 Uber Eats 菜單；Fooday 整理叉燒飯約 130，其餘價格為示範價
        "menu": [("叉燒飯", 130), ("脆皮燒肉飯", 140), ("燒鴨飯", 140), ("三寶飯", 160)],
        "queue": (5, 1, 1, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "永康街左撇子", "category": "簡餐", "tags": "台式,燴飯,炒飯",
        "building": "指南路二段119巷10號", "latitude": 24.98799, "longitude": 121.57661,
        "description": "指南路二段119巷內（屈臣氏旁巷子），滷肉飯、雞肉飯、燴飯；招牌炒飯已停賣",
        "avg_prep_minutes": 4,
        # 品項依網友評論（滷肉飯、雞肉飯便當、宮保雞丁、梅子雞丁）；未找到公開價目，價格為示範價
        "menu": [("滷肉飯", 80), ("雞肉飯", 90), ("宮保雞丁飯", 110), ("梅子雞丁飯", 110)],
        "queue": (3, 1, 2, 3, []),  # 5 張 → 🔴
    },
    {
        "name": "原丼力", "category": "日式", "tags": "丼飯,日式,咖哩",
        "building": "指南路二段119巷5號", "latitude": 24.98797, "longitude": 121.57648,
        "description": "指南路二段119巷內的日式丼飯與烤物，味噌湯可續", "avg_prep_minutes": 3,
        # Uber Eats 菜單價（外送平台價格）
        "menu": [("燒肉牛丼飯", 130), ("燒肉豬丼飯", 115), ("原丼力炸雞丼", 145), ("炸豬排黑咖哩飯", 190)],
        "queue": (4, 0, 1, 2, []),  # 3 張 → 🟢
    },
    {
        "name": "徐師傅海鮮什錦麵", "category": "麵", "tags": "海鮮,什錦麵,麵食",
        "building": "萬壽路8號", "latitude": 24.98804, "longitude": 121.57614,
        "description": "政大側門附近萬壽路上的海鮮什錦麵，麵可免費加量", "avg_prep_minutes": 3,
        # Dcard 政大板：海鮮什錦麵 150 元；其他品項未找到公開價目，不列
        "menu": [("海鮮什錦麵", 150)],
        "queue": (3, 1, 1, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "尚欣早午餐·宵夜", "category": "早午餐", "tags": "早午餐,蛋餅,吐司",
        "building": "指南路二段91號", "latitude": 24.98780, "longitude": 121.57532,
        "description": "政大麥當勞側（麥側）的早午餐店", "avg_prep_minutes": 2,
        # 品項依食記與網友評論；未找到公開價目，價格為示範價
        "menu": [("起司蛋餅", 45), ("薯泥吐司", 55), ("嫩佩豬里肌吐司", 70), ("煎雞腿排吐司", 80)],
        "queue": (2, 0, 1, 2, []),  # 3 張 → 🟢
    },
    # ---- 指南路一帶店家（使用者列出，實際都在指南路二段 / 萬壽路，不在達賢圖書館）----
    {
        "name": "楽坡", "category": "便當", "tags": "健康餐盒,舒肥,便當",
        "building": "指南路二段18號", "latitude": 24.98784, "longitude": 121.57449,
        "description": "楽坡 BonBox 台北政大店，舒肥健康餐盒（招牌寫作「楽坡」，也有人寫「樂坡」）",
        "avg_prep_minutes": 3,
        # 品項名稱與價格取自楽坡其他分店的 Uber Eats 菜單（連鎖菜單），政大店現場價可能不同
        "menu": [("楽坡雞腿弁當", 198), ("厚切嫩雞胸弁當", 239), ("霜降松阪豬弁當", 229), ("檸香巴沙魚弁當", 198),
                 ("綠野仙菇弁當（蔬食）", 159), ("海陸白肉蛋白", 299)],
        "queue": (4, 1, 1, 1, []),  # 3 張 × 3 分 = 9 分 → 🟢
    },
    {
        "name": "素還真", "category": "素食", "tags": "素食,蔬食,便當",
        "building": "指南路二段10號", "latitude": 24.98788, "longitude": 121.57426,
        "description": "素還真 政大店，素食自助餐與素食便當",
        "avg_prep_minutes": 2,
        # foodpanda 政大店菜單：各式素食便當 119；自助餐一份價格為示範價
        "menu": [("素食自助餐一份", 90), ("脆皮素魚排便當", 119), ("三杯杏鮑菇便當", 119), ("素豬排便當", 119),
                 ("麥克雞塊排便當（素）", 119), ("四角薯餅便當（素）", 119)],
        "queue": (3, 0, 1, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "龍角", "category": "飲料", "tags": "手搖,茶飲,飲料",
        "building": "指南路二段33號", "latitude": 24.98813, "longitude": 121.57393,
        "description": "龍角 Dragon Horn 文山政大店，手搖飲",
        "avg_prep_minutes": 2,
        # 龍角 2026 菜單中杯價（SipSpot 整理）
        "menu": [("蜜緗珍奶", 50), ("龍涎鮮奶茶", 55), ("觀音烤奶", 45), ("冬瓜雷夢", 50), ("自烘美式", 45)],
        "queue": (4, 0, 1, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "麥當勞", "category": "速食", "tags": "速食,漢堡,薯條",
        "building": "指南路二段67號", "latitude": 24.98790, "longitude": 121.57480,
        "description": "麥當勞 台北指南（政大）餐廳",
        "avg_prep_minutes": 2,
        # 2026 年 11 月麥當勞門市單點價（公開整理）；薯條（中）價格為示範價
        "menu": [("大麥克", 78), ("勁辣鷄腿堡", 78), ("麥香鷄", 48), ("麥香魚", 52), ("麥克鷄塊（6 塊）", 68), ("薯條（中）", 55)],
        "queue": (5, 1, 2, 5, []),  # 還沒做好的單合計約 13 分 → 🟡
    },
    {
        "name": "Come See Pizza", "category": "披薩", "tags": "披薩,義式,美式",
        "building": "指南路二段55號", "latitude": 24.98795, "longitude": 121.57446,
        "description": "Come See Pizza 牽絲披薩 政大店",
        "avg_prep_minutes": 3,
        # 品項依 Uber Eats 政大店介紹（蛤蠣海鮮濃湯、夏威夷、瑪格麗特、起司三重奏、焗烤筆管麵）；未找到公開價目，價格為示範價
        "menu": [("瑪格麗特披薩", 150), ("夏威夷披薩", 170), ("蛤蠣海鮮濃湯披薩", 190), ("起司三重奏披薩", 180), ("焗烤奶油培根筆管麵", 160)],
        "queue": (3, 1, 2, 3, []),  # 還沒做好的單合計約 17 分 → 🟡
    },
    {
        "name": "小確幸", "category": "簡餐", "tags": "簡餐,丼飯,咖哩",
        "building": "指南路二段45巷1號1樓", "latitude": 24.98815, "longitude": 121.57428,
        "description": "小確幸，指南路二段45巷內的平價簡餐（丼飯、咖哩、義大利麵）",
        "avg_prep_minutes": 3,
        # 品項依地圖評論摘要（雞肉丼、親子丼、雞肉咖哩、海陸義大利麵）；未找到公開價目，價格為示範價
        "menu": [("雞肉丼", 110), ("親子丼", 120), ("雞肉咖哩飯", 110), ("海陸義大利麵", 140)],
        "queue": (3, 1, 0, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "50嵐", "category": "飲料", "tags": "手搖,茶飲,飲料",
        "building": "指南路二段63號", "latitude": 24.98791, "longitude": 121.57466,
        "description": "50嵐 政大店（使用者寫作「50藍」）",
        "avg_prep_minutes": 1,
        # foodpanda 政大店菜單價
        "menu": [("珍珠奶茶", 55), ("四季春青茶", 40), ("黃金烏龍", 40), ("波霸奶茶", 55), ("檸檬綠", 55), ("紅茶拿鐵", 65)],
        "queue": (6, 1, 1, 1, []),  # 3 張 → 🟢
    },
    {
        "name": "小木屋鬆餅", "category": "甜點", "tags": "鬆餅,甜點,點心",
        "building": "指南路二段97號", "latitude": 24.98777, "longitude": 121.57550,
        "description": "小木屋鬆餅 政治大學店，甜口味與鹹口味鬆餅",
        "avg_prep_minutes": 2,
        # 小木屋鬆餅 2026 冬季菜單價（公開整理）
        "menu": [("原味鬆餅", 45), ("巧克力鬆餅", 60), ("抹茶紅豆鬆餅", 80), ("鮪魚沙拉蔬菜鬆餅", 80),
                 ("起司碳烤雞腿蔬菜鬆餅", 100), ("日式炸豬排蔬菜鬆餅", 95)],
        "queue": (3, 0, 1, 1, []),  # 2 張 → 🟢
    },
    {
        "name": "明池豆花", "category": "甜點", "tags": "豆花,甜品,冰品",
        "building": "指南路二段56號", "latitude": 24.98760, "longitude": 121.57547,
        "description": "明池豆花 政大店，豆花、雪花冰與甜湯",
        "avg_prep_minutes": 1,
        # Uber Eats 政大店菜單價
        "menu": [("綜合豆花", 65), ("花生豆花", 55), ("芋圓豆花", 55), ("紅豆豆花", 55), ("牛奶雪花冰", 100), ("紫米粥", 60)],
        "queue": (3, 0, 1, 0, []),  # 1 張 → 🟢
    },
    {
        "name": "米樂", "category": "早午餐", "tags": "飯糰,早餐,早午餐",
        "building": "萬壽路5號", "latitude": 24.98789, "longitude": 121.57582,
        "description": "米樂，萬壽路上的現捏飯糰小店",
        "avg_prep_minutes": 2,
        # 品項依地圖評論摘要（現捏飯糰、烏龍茶）；未找到政大這家的公開價目，價格為示範價
        "menu": [("招牌飯糰", 55), ("素飯糰", 50), ("鮪魚飯糰", 60), ("肉鬆飯糰", 60), ("烏龍茶", 30)],
        "queue": (3, 1, 1, 0, []),  # 2 張 → 🟢
    },
    {
        "name": "展弟拉麵店", "category": "拉麵", "tags": "拉麵,日式,咖哩",
        "building": "指南路二段60號", "latitude": 24.98758, "longitude": 121.57554,
        "description": "展弟拉麵店（展弟日式拉麵 咖哩飯），政大正門附近的平價拉麵",
        "avg_prep_minutes": 4,
        # 食記：泡菜雞排拉麵 105、蒲燒魚 80、溏心蛋 25；其餘品項與價格為示範
        "menu": [("泡菜雞排拉麵", 105), ("原味雞排拉麵", 105), ("蒜香拉麵", 100), ("雞排咖哩飯", 110), ("蒲燒魚", 80), ("溏心蛋", 25)],
        "queue": (4, 1, 1, 2, []),  # 4 張 × 4 分 ≈ 18 分 → 🟡
    },
    {
        # 使用者寫「鬼醬拉麵」；政大門口實際店名是「鬼匠拉麵 台北政大店」（指南路二段28號）
        "name": "鬼匠拉麵", "category": "拉麵", "tags": "拉麵,日式,豚骨",
        "building": "指南路二段28號", "latitude": 24.98781, "longitude": 121.57465,
        "description": "鬼匠拉麵 台北政大店，日式拉麵（使用者寫作「鬼醬拉麵」）",
        "avg_prep_minutes": 4,
        # foodpanda 政大店菜單價（外送平台價格）
        "menu": [("鬼匠豚骨拉麵套餐", 159), ("鬼匠味噌拉麵套餐", 159), ("鬼匠醬油拉麵套餐", 159), ("鬼匠泡菜拉麵套餐", 169),
                 ("蒜香豚骨拉麵套餐", 169), ("溏心蛋", 35)],
        "queue": (4, 2, 3, 3, []),  # 還沒做好的單合計約 26 分 → 🔴
    },
    # ---- 達賢圖書館 1 樓（政大 115 學年度第 1 學期餐廳商家一覽表，2026.9.2 版）----
    {
        "name": "小尚品精制火鍋", "category": "火鍋", "tags": "火鍋,鍋物",
        "building": "達賢圖書館 1 樓", "latitude": 24.98853, "longitude": 121.57880,
        "description": "小尚品精制鍋物－達賢館（政大店），萬壽路36號達賢圖書館一層",
        "avg_prep_minutes": 4,
        # 未找到公開價目（地圖資料標示每人約 200），品項與價格為示範價
        "menu": [("低脂板腱牛鍋", 220), ("雞腿肉鍋", 190), ("蛤蜊鍋", 230), ("蔬菜鍋（素）", 170)],
        "queue": (3, 1, 2, 2, []),  # 還沒做好的單合計約 16 分 → 🟡
    },
    {
        "name": "小廢墟咖啡館", "category": "咖啡", "tags": "咖啡,甜點,下午茶",
        "building": "達賢圖書館 1 樓（湖畔）", "latitude": 24.98853, "longitude": 121.57880,
        "description": "Ruins Coffee Roasters 廢墟咖啡湖村店，達賢圖書館旁湖畔",
        "avg_prep_minutes": 2,
        # 未找到公開價目，品項與價格為示範價
        "menu": [("美式咖啡", 100), ("拿鐵", 130), ("手沖單品咖啡", 150), ("巴斯克乳酪蛋糕", 140)],
        "queue": (2, 0, 1, 0, []),  # 1 張 → 🟢
    },
    {
        # 地址：116臺北市文山區萬興里萬壽路3號（米樂 萬壽路5號 隔壁），離政大約步行 3 分鐘
        # 座標：OpenStreetMap 門牌節點 10785115258（萬壽路 3號）24.9879092, 121.5757691
        "name": "樂甜冰室", "category": "甜點", "tags": "冰品,雪花冰,刨冰,甜點",
        "building": "萬壽路3號", "latitude": 24.98791, "longitude": 121.57577,
        "description": "樂甜冰室，雪花冰與刨冰專賣，萬壽路3號（米樂隔壁），離政大約步行 3 分鐘。營業 11:30–21:30，週日公休；可內用、外帶，只收現金",
        "avg_prep_minutes": 3,
        # 使用者提供的店家貼文：雪花清冰 70，每加一種配料 +10；例：抹茶雪花冰＋粉角＋芋圓 = 90（這兩項為真實價）
        # 另有固定搭配「雪花1號」～「雪花11號」，以及每日限量的 檸檬愛玉、番茄梅冰沙，價格未知 → 示範價
        "menu": [("雪花清冰", 70), ("抹茶雪花冰（粉角＋芋圓）", 90),
                 ("雪花1號", 90), ("雪花5號", 100), ("雪花11號", 110),  # 示範價
                 ("檸檬愛玉（每日限量）", 70), ("番茄梅冰沙（每日限量）", 80)],  # 示範價
        "queue": (3, 1, 1, 0, []),  # 2 張 → 🟢
    },
]


# Google 地圖星等快照（2026-12-12 查詢）：店名 → (星等, 評論數)。
# 來源是轉載 Google 地圖店家資料的公開頁面（exa.ai Places、footinder.app），不是即時資料；
# 查不到的店（阿關麵店、牽牽手早午餐、胖子炸雞、政大原汁牛肉麵、八哥重慶酸辣粉、小木屋鬆餅）留空，學生端就不顯示。
RATINGS_AS_OF = "2026-12-12"
GOOGLE_RATINGS: dict[str, tuple[float, int]] = {
    "允浩自助餐": (4.2, 22),
    "學姊廚房": (4.7, 24),
    "得正#台北政大計劃": (3.0, 130),
    "大隻佬食堂": (4.5, 1119),
    "八方雲集 政大店": (3.4, 529),
    "給力盒子-政大店": (3.6, 37),
    "雞肉本家 政大店": (4.2, 116),
    "阿里郎韓國小吃": (3.7, 761),
    "花漾夯夯鍋-政大店": (4.7, 2212),
    "喜記港式燒臘": (4.3, 96),
    "永康街左撇子": (4.0, 369),
    "原丼力": (4.1, 141),
    "徐師傅海鮮什錦麵": (5.0, 115),
    "尚欣早午餐·宵夜": (4.1, 98),
    "楽坡": (4.7, 326),
    "素還真": (4.4, 342),
    "龍角": (4.6, 855),
    "麥當勞": (3.0, 1565),
    "Come See Pizza": (4.1, 178),
    "小確幸": (3.8, 179),
    "50嵐": (4.0, 189),
    "明池豆花": (3.7, 289),
    "米樂": (4.6, 8),
    "展弟拉麵店": (4.2, 123),
    "鬼匠拉麵": (4.0, 508),
    "小尚品精制火鍋": (4.6, 124),
    "小廢墟咖啡館": (4.3, 230),
}


# 課堂 demo 學生（DEMO.md 預備顧客）。種子資料不可使用這個身分，
# 否則學生一端開 app、一填這個手機就會看到別人的等候／歷史訂單。
DEMO_STUDENT_NAME = "陳小美"
DEMO_STUDENT_PHONE = "0912345678"

# 範例顧客的姓名與手機（虛構），輪流掛在店家佇列訂單上。不含上面的 demo 學生。
SAMPLE_CUSTOMERS = [
    ("林志偉", "0922333444"),
    ("黃雅婷", "0933123456"),
    ("張家豪", "0955678901"),
    ("吳佩珊", "0966789012"),
    ("劉冠宇", "0977890123"),
    ("蔡佳玲", "0988901234"),
    ("周建宏", "0911002233"),
    ("許雅芳", "0922113344"),
    ("鄭冠廷", "0933224455"),
    ("謝怡君", "0955335566"),
    ("馮俊傑", "0966446677"),
    ("蘇欣怡", "0977557788"),
    ("葉宗翰", "0988668899"),
    ("羅佳慧", "0911778899"),
    ("高子軒", "0922889900"),
    ("江筱琪", "0933990011"),
    ("馬志成", "0955001122"),
    ("韓雨婷", "0966112233"),
    ("曾柏翰", "0977223344"),
]


def build_orders(store: Store, queue: tuple, now, number_offset: int = 0) -> tuple[list[Order], list[OrderFeedback]]:
    """依 queue 設定產生今天的訂單：號碼從 1 開始，線上 / 櫃台交錯，時間由早到晚。"""
    done, ready, preparing, pending, feedback = queue
    prep = store.avg_prep_minutes
    menu = store.menu_items
    statuses = (
        [OrderStatus.picked_up] * done + [OrderStatus.ready] * ready
        + [OrderStatus.preparing] * preparing + [OrderStatus.pending] * pending
    )
    total = len(statuses)
    orders: list[Order] = []
    for idx, status in enumerate(statuses):
        number = idx + 1 + number_offset
        # 每 3 張有 1 張是櫃台點的；櫃台客人一半不留姓名和手機（現場沒報）
        source = OrderSource.counter if number % 3 == 0 else OrderSource.online
        name, phone = SAMPLE_CUSTOMERS[(store.id * 3 + idx) % len(SAMPLE_CUSTOMERS)]
        if source == OrderSource.counter and number % 2 == 1:
            name, phone = None, None
        created = now - timedelta(minutes=(total - idx) * 3 + 1)  # 越前面的號碼越早下單
        item = menu[idx % len(menu)]
        qty = 2 if idx % 4 == 3 else 1
        order = Order(
            store_id=store.id, source=source, business_date=business_date(now), pickup_number=number,
            customer_name=name, phone=phone, status=status, total_price=item.price * qty,
            created_at=created, updated_at=created,
            initial_wait_minutes=prep * 2, initial_estimated_ready_at=created + timedelta(minutes=prep * 2),
        )
        order.items = [OrderItem(menu_item_id=item.id, name=item.name, unit_price=item.price, quantity=qty)]
        if status in (OrderStatus.preparing, OrderStatus.ready, OrderStatus.picked_up):
            order.started_at = created + timedelta(minutes=1)
        if status in (OrderStatus.ready, OrderStatus.picked_up):
            # 實際製作時間 ≈ 每單分鐘（稍微上下浮動），提供「最近實際製作時間」的資料。
            # 大隻佬食堂的歷史訂單依品項有不同的製餐時間，今天的訂單也照同樣的品項時間，平均才一致
            actual = max(1.0, actual_prep(store, item.name) * qty + (0, 0.5, -0.5, 0)[idx % 4])
            order.ready_at = order.started_at + timedelta(minutes=actual)
        if status == OrderStatus.picked_up:
            order.picked_up_at = order.ready_at + timedelta(minutes=1)
        if status == OrderStatus.preparing:
            order.started_at = now - timedelta(minutes=1)  # 剛開始做
        order.updated_at = order.picked_up_at or order.ready_at or order.started_at or created
        orders.append(order)
    feedbacks = [
        OrderFeedback(order_id=0, store_id=store.id, delta_minutes=d, created_at=now - timedelta(minutes=20 - k))
        for k, d in enumerate(feedback)
    ]
    return orders, feedbacks


# ---------------------------------------------------------------------------
# 報表用的歷史訂單（只給大隻佬食堂）：亂數但固定種子，每次 seed 結果一樣
# ---------------------------------------------------------------------------
HISTORY_STORE_NAME = "大隻佬食堂"
ITEM_WEIGHTS = [38, 17, 20, 15, 10]  # 對應菜單順序：牛肉麵 / 半筋半肉 / 蔥燒雞腿乾麵 / 紅燒牛肉飯 / 紅油抄手
HOUR_WEIGHTS = {8: 1, 9: 3, 10: 4, 11: 10, 12: 22, 13: 14, 14: 3, 15: 2, 16: 3, 17: 7, 18: 9, 19: 3, 20: 1}


def _local_to_utc(d: date, hour: int, minute: int) -> datetime:
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=BUSINESS_TZ).astimezone(utc_now().tzinfo)


def _history_order(store: Store, rng: random.Random, d: date, hour: int, number: int) -> Order:
    """一張已取餐的歷史訂單：1~3 種品項，偶爾買 2 份。"""
    menu = store.menu_items
    lines = rng.choices(range(len(menu)), weights=ITEM_WEIGHTS[: len(menu)], k=rng.choices([1, 2, 3], [60, 30, 10])[0])
    picked = sorted(set(lines))
    created = _local_to_utc(d, hour, rng.randrange(0, 60))
    order = Order(
        store_id=store.id, source=OrderSource.counter if rng.random() < 0.3 else OrderSource.online,
        business_date=d.isoformat(), pickup_number=number, status=OrderStatus.picked_up,
        created_at=created,
        initial_wait_minutes=store.avg_prep_minutes * 2,
        initial_estimated_ready_at=created + timedelta(minutes=store.avg_prep_minutes * 2),
    )
    order.items = []
    for i in picked:
        qty = 2 if rng.random() < 0.15 else 1
        order.items.append(OrderItem(menu_item_id=menu[i].id, name=menu[i].name, unit_price=menu[i].price, quantity=qty))
    order.total_price = sum(it.unit_price * it.quantity for it in order.items)
    # 時間點：下單 →（約 1 分）接單開始製作 →（這一單的製餐時間）做好 →（客人來拿，0~4 分）取餐
    # 製餐時間 = 訂單裡每個品項的示範每份時間 × 份數，加總後再乘上隨機浮動（見 ITEM_PREP）
    base = sum(actual_prep(store, it.name) * it.quantity for it in order.items)
    prep = max(1.0, base * rng.uniform(0.8, 1.2))
    order.started_at = created + timedelta(minutes=rng.uniform(0.5, 1.5))
    order.ready_at = order.started_at + timedelta(minutes=prep)
    order.picked_up_at = order.ready_at + timedelta(minutes=rng.uniform(0.5, 4))
    order.updated_at = order.picked_up_at
    return order


def build_history(store: Store, now) -> tuple[list[Order], int]:
    """回傳 (歷史訂單, 今天稍早已經用掉的取餐號碼數)。去年 1 月 1 日到昨天 + 今天稍早的時段。"""
    rng = random.Random(20261207)
    today = date.fromisoformat(business_date(now))
    d = date(today.year - 1, 1, 1)
    orders: list[Order] = []
    hours = list(HOUR_WEIGHTS)
    weights = list(HOUR_WEIGHTS.values())
    while d < today:
        if d.weekday() >= 5:
            n = rng.choice([0, 0, 2, 4])  # 週末學生少
        else:
            base = 30
            if d.month in (7, 8):
                base = 8  # 暑假
            elif d.month in (1, 2) and (d.month == 2 or d.day > 15):
                base = 12  # 寒假
            n = max(0, int(rng.gauss(base, base * 0.18)))
        hrs = sorted(rng.choices(hours, weights=weights, k=n))
        for number, h in enumerate(hrs, start=1):
            orders.append(_history_order(store, rng, d, h, number))
        d += timedelta(days=1)

    # 今天稍早（8 點到現在的前一個小時）：讓「今天」的小時圖不是只有最後幾分鐘
    local_now = now.astimezone(BUSINESS_TZ)
    earlier_hours = sorted(rng.choices(
        [h for h in hours if h < local_now.hour], weights=[HOUR_WEIGHTS[h] for h in hours if h < local_now.hour], k=18,
    )) if local_now.hour > 8 else []
    for number, h in enumerate(earlier_hours, start=1):
        orders.append(_history_order(store, rng, today, h, number))
    return orders, len(earlier_hours)


# 品項製餐時間（示範，每一份幾分鐘）：(店家, 品項) → (預設製餐時間, 歷史訂單的實際每份製餐時間)
# 等待時間 = 還沒做好的每一張單 Σ（品項製餐時間 × 份數），所以預設值挑得讓各店紅綠燈仍有綠 / 黃 / 紅。
# 大隻佬食堂的預設故意比實際平均略低，店家可以在「品項設定」按「套用平均」改用實際值。
# 製餐時間 = 接單開始製作 → 做好了。沒列到的品項：預設 = 舊的店家每單分鐘（只拿來產生範例資料）。
ITEM_PREP: dict[tuple[str, str], tuple[int, float]] = {
    # 大隻佬食堂
    ("大隻佬食堂", "牛肉麵"): (2, 3.0),
    ("大隻佬食堂", "半筋半肉牛肉麵"): (3, 3.5),
    ("大隻佬食堂", "蔥燒雞腿乾麵"): (2, 2.5),
    ("大隻佬食堂", "紅燒牛肉飯"): (2, 2.5),
    ("大隻佬食堂", "紅油抄手"): (1, 1.5),
}


def demo_prep(store: Store, item_name: str) -> int:
    return ITEM_PREP.get((store.name, item_name), (store.avg_prep_minutes, 0))[0]


def actual_prep(store: Store, item_name: str) -> float:
    """歷史訂單裡這個品項的示範實際製餐時間（沒列到 = 店家每單分鐘）。"""
    return ITEM_PREP.get((store.name, item_name), (0, store.avg_prep_minutes))[1]


# 示範成本：大約售價的 38–50%。大隻佬食堂用手動指定的值，其中「紅油抄手」故意不設
STORE6_COSTS = {"牛肉麵": 58, "半筋半肉牛肉麵": 72, "蔥燒雞腿乾麵": 52, "紅燒牛肉飯": 60, "紅油抄手": None}


def demo_cost(store_name: str, item_name: str, price: int) -> int | None:
    if store_name == HISTORY_STORE_NAME:
        return STORE6_COSTS.get(item_name)
    ratio = 0.38 + (sum(map(ord, store_name + item_name)) % 13) / 100  # 0.38 ~ 0.50，固定不隨機
    return round(price * ratio)


def seed() -> None:
    from app import models  # noqa: F401  （確保資料表定義已載入）

    # 刪掉所有資料表再重建 = 清空資料庫（也把舊版的回報資料表一起清掉）
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS queuereport")
    SQLModel.metadata.drop_all(engine)
    create_db_and_tables()

    now = utc_now()
    order_count = 0
    with Session(engine) as session:
        for sample in SAMPLE_STORES:
            data = dict(sample)  # 複製一份再 pop，才不會改到原本的範例資料
            menu = data.pop("menu")
            queue = data.pop("queue")
            if store_rating := GOOGLE_RATINGS.get(data["name"]):
                data["rating"], data["rating_count"], data["ratings_as_of"] = *store_rating, RATINGS_AS_OF
            data.update(hours_fields(data["name"]))  # 每週營業時間（見 seed_hours.py）
            store = Store(**data)  # ** 把字典展開成關鍵字參數：Store(name=..., category=..., ...)
            # 透過 Relationship 直接把菜單掛在店家底下，commit 時會一起存進去
            store.menu_items = [
                MenuItem(name=n, price=p, unit_cost=demo_cost(store.name, n, p), default_prep_minutes=demo_prep(store, n))
                for n, p in menu
            ]
            session.add(store)
            session.flush()  # 先拿到 store.id 和菜單 id，下面的訂單要用

            history: list[Order] = []
            used_numbers = 0
            if store.name == HISTORY_STORE_NAME:
                history, used_numbers = build_history(store, now)
            orders, feedbacks = build_orders(store, queue, now, number_offset=used_numbers)
            session.add_all(history)
            session.add_all(orders)
            session.flush()
            # 回饋掛在「已取餐」的訂單上，並給點數（跟真的回饋一樣）
            done_orders = [o for o in orders if o.status == OrderStatus.picked_up]
            for order in done_orders:
                if order.phone:
                    session.add(PointEntry(phone=order.phone, delta=config.POINTS_PER_ORDER,
                                           reason="order_completed", order_id=order.id, created_at=order.picked_up_at))
            for fb, order in zip(feedbacks, reversed(done_orders)):
                fb.order_id = order.id
                if order.phone:
                    fb.points_awarded = config.POINTS_PER_FEEDBACK
                    session.add(PointEntry(phone=order.phone, delta=config.POINTS_PER_FEEDBACK,
                                           reason="eta_feedback", order_id=order.id, created_at=fb.created_at))
                session.add(fb)
            order_count += len(orders) + len(history)
        session.commit()

        # 再確認一次：demo 學生身上不能留下種子訂單或點數
        from sqlmodel import select
        leftover_orders = session.exec(select(Order).where(Order.phone == DEMO_STUDENT_PHONE)).all()
        leftover_points = session.exec(select(PointEntry).where(PointEntry.phone == DEMO_STUDENT_PHONE)).all()
        if leftover_orders or leftover_points:
            raise RuntimeError(
                f"種子資料不可掛在 {DEMO_STUDENT_NAME} / {DEMO_STUDENT_PHONE} 名下"
                f"（訂單 {len(leftover_orders)}、點數 {len(leftover_points)}）"
            )
        account_count = create_demo_accounts(session)
    from seed_leaderboard import ensure_week_orders

    ensure_week_orders(engine)
    print(f"已建立 {len(SAMPLE_STORES)} 家範例店家、{order_count} 張範例訂單 ✅")
    print(f"已建立 {account_count} 個 demo 帳號：管理員 {ADMIN_LOGIN} / {ADMIN_PASSWORD}、"
          f"店家 store<店家 id> / {STORE_PASSWORD}（大隻佬食堂 = store6）、學生 {DEMO_STUDENT_PHONE} / {DEMO_STUDENT_PASSWORD}")
    print(f"課堂 demo 學生（{DEMO_STUDENT_NAME} / {DEMO_STUDENT_PHONE}）沒有種子訂單，點數從 0 開始")


if __name__ == "__main__":
    seed()
