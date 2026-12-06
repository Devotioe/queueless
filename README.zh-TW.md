# Queueless 政大午餐分流

[English](README.md) | **繁體中文**

中午 12 點大家都擠在同一家店排隊？Queueless 讓政大學生**出發前先看哪家店人少**，而且像麥當勞一樣，**所有點餐都由系統接管**：

- 🧾 **線上預購和現場櫃台點餐進同一個佇列**：每家店**每天一組取餐號碼**（001、002…），不管是手機點的還是櫃台點的
- 🟢🟡🔴 紅綠燈**只由號碼佇列算出來**：還沒做好的訂單數 × 每單分鐘（< 10 分綠、10–20 分黃、> 20 分紅），學生不用再回報排隊人數
- 📱 學生點完餐會看到**自己的號碼、前面還有幾張單、預計幾點可取餐**。頂部通知分兩階段：店家按「開始製作」時滑下黃色「**店家已接單，製作中**」，做好時再換成紅色「**可以取餐了！**」（點通知可回到訂單頁；分頁標題在可取餐時也會變）
- 📋 首頁上方的「**我的訂單**」**只有目前進行中的單**才會出現（已下單 / 製作中 / 可取餐，或已取餐但還沒回饋）。取餐並回饋或按「不回報」之後（或超過 30 分鐘），會從首頁消失，完整列表在右上 **☰ → 訂單**：上面是進行中的單，下面是「**點餐紀錄**」
- ⏱ 取餐後可以回饋**「比預估早、準時還是晚」**，再用**下拉選單選幾分鐘**（1–10、15、20、25、30）。不想回報可以按**「不回報」**，略過的資料不會拿來校正。回饋用來校正預計完成時間、給店家看準確度，**不會影響紅綠燈**
- ⭐ 點數：有填手機的訂單取餐完成 +5 點，取餐後回饋 +3 點（每張訂單一次），15 點 = 折抵 NT$5。點數和「我的訂單」都用手機號碼查。右上 **☰** 選單有**帳號**（姓名和手機，可改或清除）、**點數**、**訂單**
- 🌙 學生端 ⚙️ 可以選**淺色 / 暗色 / 跟隨系統**（記在瀏覽器，預設跟隨裝置）。店家端維持淺色
- 📊 **店家報表**（`#reports`）：今天 / 本月 / 本年（也能選指定的日、月、年）：訂單數、營收、成本、盈餘、毛利率、營收圖表（依小時 / 日 / 月）、**各品項佔比圓餅圖**（可切換營收 / 數量 / 盈餘，很小的片會合到「其他」）、可排序的各品項銷售表，還能在瀏覽器匯出 CSV。每個品項可以設定**單位成本**（`#costs`）；沒設成本的品項營收照算，但不列入盈餘（也不進盈餘圓餅圖）並標「未設定成本」。只計**已取餐**的訂單。🔒 這些資料只存在店家自己的資料庫，不會傳送給 Queueless；學生端 API 也看不到成本
- 🏪 店家端有**櫃台點餐畫面**（點菜單 → 建立訂單 → 告訴客人號碼）、**訂單看板**（線上 + 櫃台混在一起、號碼大字、來源標籤）和可以投影的**叫號螢幕**；也能暫停接單、調整每單分鐘
- 🌐 兩個前端（含叫號螢幕）都支援**繁體中文 / English**：點頁首的 ⚙️ 齒輪切換，選擇會記在瀏覽器；第一次來會跟著瀏覽器語言（非英文就用繁中）。店名、菜名維持中文。學生用**姓名 + 台灣手機號碼**辨識自己（不是學號）

> ⚠️ 本機（`python demo.py`）**不用登入**：學生自己輸入**姓名和台灣手機號碼**（09xxxxxxxx）、店家自己選是哪家店。店家看板會顯示姓名和遮罩後的手機（例如 0912-***-678）。
> 搭配 Supabase 部署時會啟用**政大 Google 登入**（限 @g.nccu.edu.tw）：學生用學校帳號點餐、查點數；每家店只有店長能管理（政大帳號或一般 Gmail 都可以）（見「部署」）。
> `seed.py` 的店名與位置是**政大校內／指南路一帶的真實商家**。菜單盡量依公開資料；**部分價格是示範價**。訂單、佇列和回饋仍是 demo 用的範例資料，不是真實排隊狀況。佇列與報表訂單不會掛在課堂 demo 學生（陳小美 / 0912-345-678）名下，重新 seed 後這支手機的訂單和點數都是 0。

---

## 專案結構（三端）

```
queueless/
├── demo.py           一鍵啟動 demo（macOS / Linux / Windows 通用；見 DEMO.md）
├── DEMO.md           4–5 分鐘課堂 demo 腳本
├── render.yaml       後端的 Render 部署設定（見「部署」）
├── backend/          後端：Python + FastAPI，本機 SQLite／部署用 PostgreSQL（資料和邏輯都在這）
│   ├── app/
│   │   ├── main.py        入口：建立 FastAPI、設定 CORS、掛上路由
│   │   ├── config.py      所有可調整的數字（紅綠燈門檻、預設每單分鐘、點數、回饋校正）
│   │   ├── database.py    連線到 SQLite 資料庫
│   │   ├── models.py      資料表 & API 資料格式（店家、菜單、訂單、取餐後回饋、點數）
│   │   ├── services.py    商業邏輯：取餐號碼、等待時間、紅綠燈、預計完成時間、點數
│   │   ├── reports.py     店家營業報表（日 / 月 / 年的合計、品項、時間序列）
│   │   └── routers/
│   │       ├── student.py 學生端 API
│   │       └── store.py   店家端 API（櫃台、看板、成本、報表）
│   ├── seed.py            放範例資料（13 家政大周邊真實店名，含示範菜單、訂單與成本）
│   └── requirements.txt   Python 套件清單
├── web-student/      學生端網頁：React + TypeScript + Vite（手機優先）  → port 5173
└── web-store/        店家端網頁：React + TypeScript + Vite（平板/電腦） → port 5174
                      （#counter / #board / #calling / #reports / #costs，
                      例如 http://localhost:5174/?store=6#calling）
```

## 三端怎麼溝通？

```
 學生的手機瀏覽器                      店家的平板/電腦
 web-student (5173)                   web-store (5174)
        │   HTTP + JSON (fetch)              │
        └──────────────┬─────────────────────┘
                       ▼
              backend (FastAPI, 8000)
                       │ SQLModel
                       ▼
               SQLite：queueless.db
```

- 兩個前端**不會直接碰資料庫**，只會用 `fetch()` 呼叫後端的 API（網址 + JSON）。
- 後端負責檢查資料、計算等待時間、存進資料庫，再把結果用 JSON 回傳。
- 前端每隔幾秒重新問一次後端（叫做 **polling 輪詢**），畫面就會自動更新。
- 因為前端（5173/5174）和後端（8000）是不同的網址，後端有設定 **CORS** 允許它們呼叫。

### 預估等待時間怎麼算？（`backend/app/services.py`）

1. **號碼佇列**：這家店還沒做好的訂單（已下單 + 製作中），**線上和櫃台一起算**。
2. **每單分鐘**：店家自己設定（預設值是 `config.py` 的 `DEFAULT_PREP_MINUTES`）；最近有 3 筆以上「開始製作 → 做好了」的實際紀錄時，會跟實際時間的中位數取平均（限制在設定值的 0.5–2 倍）。
3. **店家等待 = 1 × 2**，換成顏色：**< 10 分綠色、10–20 分黃色、> 20 分紅色**。只看號碼佇列，學生回饋**不會**拿來算紅綠燈。
4. **個別訂單**：前面還有幾張 = 比我早下單、還沒做好的訂單數；大約再幾分鐘 ≈（前面幾張 + 我這張）× 每單分鐘（已經在做的話會扣掉做了多久）。
5. **早 / 晚回饋校正**：一家店最近有 3 筆以上回饋時，用「早 / 晚幾分鐘」的中位數微調**個別訂單的預計完成時間**（最多 ±10 分鐘）；紅綠燈不變。

這些數字全部都在 `backend/app/config.py`，可以自己調。

---

## 最快的方式：一鍵啟動

**macOS、Linux、Windows 都用同一個指令**。需要 Python 3.10+ 和 Node.js 18+（不用再裝別的）。在專案資料夾執行：

```bash
python demo.py              # 重設範例資料，啟動後端 + 兩個前端（Ctrl+C 全部關掉）
python demo.py --keep-data  # 保留現有資料庫
python demo.py --lan        # 同一個 Wi-Fi 的手機也能連
```

Mac 如果沒有 `python` 這個指令，改打 `python3 demo.py`。第一次執行會自動安裝套件（需要網路），學生端會用預設瀏覽器自動打開。課堂 demo 流程請看 [DEMO.md](DEMO.md)。

## 第一次執行（一步一步來）

### 0. 需要先安裝的東西

| 工具 | 用途 | 檢查指令 |
| --- | --- | --- |
| Python 3.10 以上 | 跑後端 | `python3 --version` |
| Node.js 20 以上（內含 npm） | 跑前端 | `node --version`、`npm --version` |

沒有 Node.js 的話：到 <https://nodejs.org> 下載 LTS 版安裝，或用 Homebrew：`brew install node`。

需要開 **3 個終端機視窗**，分別跑後端、學生端、店家端。

### 1. 後端（終端機 1）

```bash
cd backend
python3 -m venv .venv            # 建立虛擬環境（只要做一次）
source .venv/bin/activate        # 啟用虛擬環境（每次開新終端機都要做；成功的話前面會出現 (.venv)）
pip install -r requirements.txt  # 安裝套件（只要做一次，或 requirements.txt 有改時）
python seed.py                   # 放範例資料（⚠️ 會清空資料庫）
uvicorn app.main:app --reload    # 啟動！改程式碼會自動重啟
```

打開 <http://localhost:8000/docs> 可以看到**自動產生的 API 文件**，每個 API 都能直接按「Try it out」測試，學後端超好用。

### 2. 學生端（終端機 2）

```bash
cd web-student
npm install      # 只要做一次
npm run dev
```

打開 <http://localhost:5173>

### 3. 店家端（終端機 3）

```bash
cd web-store
npm install      # 只要做一次
npm run dev
```

打開 <http://localhost:5174>，右上角選一家店。

### 試試看完整流程

1. 學生端點「大隻佬食堂」→ 加一份牛肉麵 → 輸入姓名和手機（例如 陳小美 / 0912-345-678）→ 送出訂單 → 拿到取餐號碼、前面幾張單、預計幾點可取餐
2. 店家端右上選「大隻佬食堂」→「🧾 櫃台點餐」點幾樣 → 建立訂單 → 跳出大大的號碼給現場客人（就是學生號碼的下一號）
3.「📋 訂單看板」：線上和櫃台的訂單在同一個佇列。把前面的訂單按「開始製作」→「做好了（叫號）」，學生端的「前面還有 N 張」會變少
4. 學生那張按「開始製作」→ 學生端頂部滑下黃色「店家已接單，製作中」；再按「做好了（叫號）」→ 換成紅色「可以取餐了！」（約 6 秒後消失，也可點關閉）。訂單頁出現黃色橫幅和「我已取餐」按鈕，「📣 叫號螢幕」出現號碼。學生或店家誰先按「我已取餐 / 已取餐」都算數 → 有留手機就 +5 點，號碼隨即離開叫號螢幕
5. 學生端訂單頁選「晚」（或早 / 準時），需要時再用下拉選單選分鐘，按送出 → +3 點；或按「不回報」略過。店家端的準確度統計會更新（略過的不算）。回饋或不回報之後，這張單會從首頁消失，改在 ☰ → 訂單 的「點餐紀錄」
6. 兩端都可以點 ⚙️ 切換繁體中文 / English。學生端 ⚙️ 還可以選淺色 / 暗色 / 跟隨系統
7. 店家端「📊 營業報表」：看今天 / 本月 / 本年的訂單、營收、成本與盈餘，有長條圖、**各品項佔比圓餅圖**，還能匯出 CSV。旁邊就是「💲 成本設定」。這些都只留在店家自己的電腦裡

### 其他常用指令

```bash
npm run typecheck   # 只檢查 TypeScript 型別
npm run build       # 打包成正式版（輸出到 dist/）
```

### 改後端網址（例如用手機測試）

前端預設連「目前網頁的主機 + :8000」（電腦上就是 `localhost:8000`，手機用電腦 IP 開就會連電腦 IP:8000）。要改的話，在 `web-student/` 或 `web-store/` 裡把 `.env.example` 複製成 `.env`，修改 `VITE_API_BASE_URL`，再重新 `npm run dev`。

用手機測試（同一個 Wi-Fi）：執行 `python demo.py --lan`，開它印出來的網址。後端的 CORS 已經允許區網 IP（192.168.x.x / 10.x.x.x / 172.16–31.x.x）的 5173 / 5174。

> 從舊版（學生回報排隊）升級？資料庫格式變了，請執行一次 `python seed.py`（或直接 `python demo.py`）重建。

---

## 部署（免費方案）

| 部分 | 服務 | 注意 |
| --- | --- | --- |
| 資料庫 | [Supabase](https://supabase.com)（PostgreSQL） | 免費專案 7 天沒人用會暫停，到後台按恢復即可 |
| 後端 | [Render](https://render.com) 免費 Web Service | 閒置 15 分鐘會休眠，之後第一個請求要等約 1 分鐘。demo 前先打開網站暖機 |
| 兩個前端 | [Vercel](https://vercel.com) | 每個前端各一個專案 |

本機開發完全不變：沒設定 `DATABASE_URL` 時後端照樣用 SQLite。

1. **Supabase**：建立專案，在 **Connect** 複製 **Session pooler** 的連線網址（`postgresql://...`，port 5432）。Direct connection 只有 IPv6，Render 連不到。
2. **放範例資料**（只要一次）：在 `backend/`、啟用 venv 後執行（⚠️ 會清空那個資料庫）：
   ```bash
   DATABASE_URL="postgresql://..." python seed.py
   ```
3. **Render**：New → Blueprint → 選這個 repo，`render.yaml` 會建立 `queueless-api`。填入 `DATABASE_URL`（第 1 步的網址），`CORS_ORIGINS` 第 5 步再填。
4. **Vercel**：匯入這個 repo 兩次，**Root Directory** 分別選 `web-student` 和 `web-store`，各自設定環境變數 `VITE_API_BASE_URL` 為 Render 的網址（例如 `https://queueless-api.onrender.com`）。
5. 回到 Render，把 `CORS_ORIGINS` 設成兩個 Vercel 網址，用逗號分隔（例如 `https://queueless-student.vercel.app,https://queueless-store.vercel.app`）。

連線網址不要 commit 進 repo，只填在各服務的後台。

### 政大 Google 登入

後端設定 `SUPABASE_URL`、前端設定 `VITE_SUPABASE_URL` 和 `VITE_SUPABASE_ANON_KEY` 之後就會啟用登入；都留空就跟本機一樣不用登入。

- 店家列表（紅綠燈）和叫號螢幕不用登入，任何人都能看。
- 學生要登入才能點餐、確認取餐、回饋、查點數。姓名和 email 來自 Google 帳號，不用再填姓名和手機。
- 每家店只有 `owner_email` 欄位裡的帳號能管理。店長可以用政大帳號或一般 Google 帳號（例如 Gmail）；非政大帳號要先被指定為店長才能登入，而且不能線上點餐。櫃台點餐仍可選填現場客人的手機來集點。

一次性設定（約 15 分鐘）：

1. **Google Cloud Console** → APIs & Services：
   - **OAuth consent screen**（Google Auth Platform → Audience）：User type 選 **External**（選 Internal 的話店家的 Gmail 會被擋），然後按 **Publish app**。停在「Testing」時只有列進測試使用者的帳號能登入。只用 email 和 profile 權限，不需要 Google 審核。
   - **Credentials** → Create OAuth client ID → Web application。Authorized redirect URI 填 `https://<project-ref>.supabase.co/auth/v1/callback`（Supabase 的 Google 設定頁上會顯示）。
2. **Supabase** → Authentication → Sign In / Providers → **Google**：啟用，貼上 Client ID 和 Secret。
3. **Supabase** → Authentication → URL Configuration：**Site URL** 填學生端的 Vercel 網址，**Redirect URLs** 加入兩個 Vercel 網址（想在本機測試登入，再加 `http://localhost:5173` 和 `http://localhost:5174`）。
4. **Render**：設定 `SUPABASE_URL` 為 `https://<project-ref>.supabase.co`。
5. **Vercel**（兩個專案都要）：設定 `VITE_SUPABASE_URL`（同上）和 `VITE_SUPABASE_ANON_KEY`（Supabase → Project Settings → API Keys 的 anon / publishable key），再重新部署。

後端用專案公開的 JWT 簽章金鑰檢查登入，新的 Supabase 專案預設就是這種。舊專案如果還在用舊版 JWT secret，要先在 Project Settings → JWT Keys 切換。

**指定店長**：Supabase → Table Editor → `store` 表 → 在那家店的 `owner_email` 欄填入他的 Google 帳號 email（`@g.nccu.edu.tw` 或 Gmail 都可以）。一個帳號可以管多家店；清空格子就收回權限。登入後，店家端只會列出這個帳號的店。

### 在自己電腦測試登入

`python demo.py` 永遠不用登入。想連組裡的 Supabase 專案試真正的登入，先跟專案管理員**私下**拿設定值（不要貼到群組、不要 commit），然後：

1. `backend/.env`：
   ```
   DATABASE_URL=postgresql://...     # Supabase → Connect → Session pooler
   SUPABASE_URL=https://<project-ref>.supabase.co
   ```
   在 `backend/`、啟用 venv 後啟動後端：
   ```bash
   uvicorn app.main:app --reload --env-file .env
   ```
2. `web-student/.env.supabase` 和 `web-store/.env.supabase`（兩個內容一樣）：
   ```
   VITE_API_BASE_URL=http://localhost:8000
   VITE_SUPABASE_URL=https://<project-ref>.supabase.co
   VITE_SUPABASE_ANON_KEY=sb_publishable_...
   ```
   兩個前端各自用 `npm run dev -- --mode supabase` 啟動。一般的 `npm run dev` 不會讀這個檔案，所以 `demo.py` 仍然不用登入。
3. 開 <http://localhost:5173>，⚙️ → 登入。想測店家端（<http://localhost:5174>），請管理員把你的 email 填進某家店的 `owner_email`。

這三個檔案都已經被 git 忽略。

---

## 主要 API

| 方法 | 網址 | 用途 |
| --- | --- | --- |
| GET | `/stores?q=&category=&crowd=&max_wait=&sort=wait` | 店家列表（搜尋、篩選、依等待排序） |
| GET | `/categories` | 所有類別 |
| GET | `/stores/{id}` | 店家詳細 + 正在叫的號碼 |
| GET | `/stores/{id}/menu` | 菜單 |
| GET | `/stores/{id}/calling` | 叫號螢幕資料（製作中 / 請取餐的號碼） |
| POST | `/orders` | 學生線上點餐（姓名 + 手機必填）→ 取餐號碼、前面幾張、預計時間 |
| GET | `/orders/{id}` | 查訂單（號碼、前面幾張、預計時間、可取餐） |
| POST | `/orders/{id}/pickup` | 學生按「我已取餐」（店家也可以在看板按「已取餐」） |
| POST | `/orders/{id}/feedback` | 取餐後回饋：`{"delta_minutes": -2}` = 比預估早 2 分（每張一次，+3 點）；或 `{"skipped": true}` 不回報（不加點、不列入校正） |
| GET | `/customers/{phone}/points` | 點數餘額與紀錄（用手機號碼查） |
| GET | `/customers/{phone}/orders` | 這個手機的最近訂單 |
| GET | `/me/points`、`/me/orders` | 啟用登入時：登入學生的點數和最近訂單 |
| GET | `/me/stores` | 啟用登入時：`owner_email` 是登入帳號的店家 |
| GET | `/store/{id}` | 店家後台資訊（+ 預估準確度統計） |
| PATCH | `/store/{id}/open` | 暫停 / 開始接單 |
| PATCH | `/store/{id}/prep` | 設定每單分鐘 |
| GET | `/store/{id}/menu` | 店家端菜單（含 `unit_cost`；學生端 `/stores/{id}/menu` 不含成本） |
| PATCH | `/store/{id}/menu/{item_id}/cost` | 設定 / 清除品項單位成本：`{"unit_cost": 58}` / `{"unit_cost": null}` |
| GET | `/store/{id}/report?period=day\|month\|year&date=` | 營收 / 成本 / 盈餘報表（`date` = `YYYY-MM-DD` / `YYYY-MM` / `YYYY`，不填 = 目前） |
| GET | `/store/{id}/orders` | 店家訂單看板（線上 + 櫃台） |
| POST | `/store/{id}/orders` | 櫃台點餐（姓名和手機都選填，有填手機才集點） |
| PATCH | `/store/{id}/orders/{order_id}/status` | 更新訂單狀態（pending → preparing → ready → picked_up）。取餐也可以由學生確認。有留手機，點數都算給這個號碼。 |

## Suggestions（建議）

1. ✅ **已採用（v0.2）**：與其讓使用者回報排隊人數，不如讓使用者回報**預估時間準不準**：實際比預估早或晚了幾分鐘。排隊回報已經移除；改成系統接管所有點餐（線上 + 櫃台，每家店一組號碼），紅綠燈只看號碼佇列，取餐後的早 / 晚回饋用來校正預計完成時間，並在店家端顯示準確度。

## TODO（之後的階段）

- [x] 學校 Google 帳號登入（限 @g.nccu.edu.tw），用登入資訊取代手動輸入的姓名和手機（搭配 Supabase 部署時）
- [x] 店家帳號登入，只能管理自己的店（`owner_email`）
- [ ] 點數折抵流程（扣點）
- [ ] 地圖（後端已經存了每家店的經緯度 `latitude` / `longitude`）
- [ ] 用 WebSocket 或推播取代 polling，餐點做好主動通知
- [ ] 取消 / 退款訂單；店家端標記餐點賣完
