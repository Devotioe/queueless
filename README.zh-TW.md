# Queueless 政大午餐分流

[English](README.md) | **繁體中文**

中午 12 點大家都擠在同一家店排隊？Queueless 讓政大學生**出發前先看哪家店人少**，而且像麥當勞一樣，**所有點餐都由系統接管**：

- 🧾 **線上預購和現場櫃台點餐進同一個佇列**：每家店**每天一組取餐號碼**（001、002…），不管是手機點的還是櫃台點的
- 🟢🟡🔴 紅綠燈**只由號碼佇列算出來**：還沒做好的訂單數 × 每單分鐘（< 10 分綠、10–20 分黃、> 20 分紅），學生不用再回報排隊人數
- 📱 學生點完餐會看到**自己的號碼、前面還有幾張單、預計幾點可取餐**，做好了會跳出 🔔
- ⏱ 取餐後可以回饋**「比預估早還是晚、差幾分鐘」**（早 5 / 早 2 / 準 / 晚 2 / 晚 5 或自訂），用來校正預計完成時間、給店家看準確度，**不會影響紅綠燈**
- ⭐ 點數：有填手機的訂單取餐完成 +5 點，取餐後回饋 +3 點（每張訂單一次），15 點 = 折抵 NT$5。點數和「我的訂單」都用手機號碼查
- 🏪 店家端有**櫃台點餐畫面**（點菜單 → 建立訂單 → 告訴客人號碼）、**訂單看板**（線上 + 櫃台混在一起、號碼大字、來源標籤）和可以投影的**叫號螢幕**；也能暫停接單、調整每單分鐘
- 🌐 兩個前端（含叫號螢幕）都支援**繁體中文 / English**：點頁首的 ⚙️ 齒輪切換，選擇會記在瀏覽器；第一次開會跟著瀏覽器語言（非英文就用繁中）。店名、菜名維持中文

> ⚠️ 目前是 MVP（最小可行產品），**沒有登入**：學生自己輸入**姓名和台灣手機號碼**（09xxxxxxxx）、店家自己選是哪家店。店家看板會顯示姓名和遮罩後的手機（例如 0912-***-678）。
> 之後會改用學校 Google 帳號登入（見下方 TODO）。
> `seed.py` 的店名與位置是**政大校內／指南路一帶的真實商家**。菜單盡量依公開資料；**部分價格是示範價**。訂單、佇列和回饋仍是 demo 用的範例資料，不是真實排隊狀況。

---

## 專案結構（三端）

```
queueless/
├── demo.sh           一鍵啟動 demo（macOS / Linux；見 DEMO.md）
├── demo.cmd          Windows 一鍵啟動（可雙擊；會執行 demo.ps1）
├── demo.ps1          demo.cmd 呼叫的 Windows PowerShell 5.1 腳本
├── DEMO.md           4–5 分鐘課堂 demo 腳本
├── backend/          後端：Python + FastAPI + SQLite（資料和邏輯都在這）
│   ├── app/
│   │   ├── main.py        入口：建立 FastAPI、設定 CORS、掛上路由
│   │   ├── config.py      所有可調整的數字（紅綠燈門檻、預設每單分鐘、點數、回饋校正）
│   │   ├── database.py    連線到 SQLite 資料庫
│   │   ├── models.py      資料表 & API 資料格式（店家、菜單、訂單、取餐後回饋、點數）
│   │   ├── services.py    商業邏輯：取餐號碼、等待時間、紅綠燈、預計完成時間、點數
│   │   └── routers/
│   │       ├── student.py 學生端 API
│   │       └── store.py   店家端 API（櫃台點餐、看板、設定）
│   ├── seed.py            放範例資料（13 家政大周邊真實店名，含示範菜單與訂單）
│   └── requirements.txt   Python 套件清單
├── web-student/      學生端網頁：React + TypeScript + Vite（手機優先）  → port 5173
└── web-store/        店家端網頁：React + TypeScript + Vite（平板/電腦） → port 5174
                      （#counter / #board / #calling，例如 http://localhost:5174/?store=6#calling）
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

**macOS / Linux**

```bash
./demo.sh            # 重設範例資料，啟動後端 + 兩個前端（Ctrl+C 全部關掉）
./demo.sh --keep-data
./demo.sh --lan      # 同一個 Wi-Fi 的手機也能連
```

macOS 內建的 bash 3.2 也能跑。

**Windows**（需要 Python 3.10+、Node.js 18+）：在專案資料夾雙擊 `demo.cmd`，或在 cmd / PowerShell 執行：

```bat
demo.cmd             # 重設範例資料，啟動後端 + 兩個前端（Ctrl+C 或關閉視窗全部關掉）
demo.cmd --keep-data
demo.cmd --lan       # 同一個 Wi-Fi 的手機也能連
```

`-KeepData`、`-Lan` 分別和 `--keep-data`、`--lan` 相同。學生端會用預設瀏覽器自動打開。課堂 demo 流程請看 [DEMO.md](DEMO.md)。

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
4. 學生那張按「做好了（叫號）」→ 學生端跳出 🔔 和「我已取餐」按鈕、「📣 叫號螢幕」出現號碼。學生或店家誰先按「我已取餐 / 已取餐」都算數 → 有留手機就 +5 點，號碼隨即離開叫號螢幕
5. 學生端訂單頁點「晚 2」（或早 2 / 準…）→ +3 點，店家端的準確度統計會更新
6. 兩端都可以點 ⚙️ 切換繁體中文 / English

### 其他常用指令

```bash
npm run typecheck   # 只檢查 TypeScript 型別
npm run build       # 打包成正式版（輸出到 dist/）
```

### 改後端網址（例如用手機測試）

前端預設連「目前網頁的主機 + :8000」（電腦上就是 `localhost:8000`，手機用電腦 IP 開就會連電腦 IP:8000）。要改的話，在 `web-student/` 或 `web-store/` 裡把 `.env.example` 複製成 `.env`，修改 `VITE_API_BASE_URL`，再重新 `npm run dev`。

用手機測試（同一個 Wi-Fi）：執行 `./demo.sh --lan` 或 `demo.cmd --lan`，開它印出來的網址。後端的 CORS 已經允許區網 IP（192.168.x.x / 10.x.x.x / 172.16–31.x.x）的 5173 / 5174。

> 從舊版（學生回報排隊）升級？資料庫格式變了，請執行一次 `python seed.py`（或直接 `./demo.sh` / `demo.cmd`）重建。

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
| POST | `/orders/{id}/feedback` | 取餐後回饋：`{"delta_minutes": -2}` = 比預估早 2 分（每張一次，+3 點） |
| GET | `/customers/{phone}/points` | 點數餘額與紀錄（用手機號碼查） |
| GET | `/customers/{phone}/orders` | 這個手機的最近訂單 |
| GET | `/store/{id}` | 店家後台資訊（+ 預估準確度統計） |
| PATCH | `/store/{id}/open` | 暫停 / 開始接單 |
| PATCH | `/store/{id}/prep` | 設定每單分鐘 |
| GET | `/store/{id}/orders` | 店家訂單看板（線上 + 櫃台） |
| POST | `/store/{id}/orders` | 櫃台點餐（姓名和手機都選填，有填手機才集點） |
| PATCH | `/store/{id}/orders/{order_id}/status` | 更新訂單狀態（pending → preparing → ready → picked_up）。取餐也可以由學生確認。有留手機，點數都算給這個號碼。 |

## Suggestions（建議）

1. ✅ **已採用（v0.2）**：與其讓使用者回報排隊人數，不如讓使用者回報**預估時間準不準**：實際比預估早或晚了幾分鐘。排隊回報已經移除；改成系統接管所有點餐（線上 + 櫃台，每家店一組號碼），紅綠燈只看號碼佇列，取餐後的早 / 晚回饋用來校正預計完成時間，並在店家端顯示準確度。

## TODO（之後的階段）

- [ ] 學校 Google 帳號登入（限 @nccu.edu.tw），用登入資訊取代手動輸入的姓名和手機
- [ ] 店家帳號登入，只能管理自己的店
- [ ] 點數折抵流程（扣點）
- [ ] 地圖（後端已經存了每家店的經緯度 `latitude` / `longitude`）
- [ ] 用 WebSocket 或推播取代 polling，餐點做好主動通知
- [ ] 取消 / 退款訂單；店家端標記餐點賣完
