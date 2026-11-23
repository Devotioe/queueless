# Queueless 政大午餐分流

[English](README.md) | **繁體中文**

中午 12 點大家都擠在同一家店排隊？Queueless 讓政大學生**排隊前先看哪家店人少**：

- 🟢🟡🔴 每家店用紅綠燈顯示擁擠程度（依「預估等待分鐘」）
- 📣 學生花 10 秒**回報排隊狀況**（排幾個人 / 還要等幾分 / 號碼牌），回報可以**賺點數**（15 點 = 折抵 NT$5）
- 🏪 店家可以自己設定目前要等多久、開關營業
- 🧾 也可以**預先點餐**，做好了再去拿（次要功能）

> ⚠️ 目前是 MVP（最小可行產品），**沒有登入**：學生自己輸入學號、店家自己選是哪家店。
> 之後會改用學校 Google 帳號登入（見下方 TODO）。

---

## 專案結構（三端）

```
queueless/
├── backend/          後端：Python + FastAPI + SQLite（資料和邏輯都在這）
│   ├── app/
│   │   ├── main.py        入口：建立 FastAPI、設定 CORS、掛上路由
│   │   ├── config.py      所有可調整的數字（紅綠燈門檻、回報有效時間、點數規則）
│   │   ├── database.py    連線到 SQLite 資料庫
│   │   ├── models.py      資料表 & API 資料格式（店家、回報、點數、菜單、訂單）
│   │   ├── services.py    商業邏輯：怎麼估計等待時間、決定顏色、算點數
│   │   └── routers/
│   │       ├── student.py 學生端 API
│   │       └── store.py   店家端 API
│   ├── seed.py            放範例資料（5 家政大附近的店）
│   └── requirements.txt   Python 套件清單
├── web-student/      學生端網頁：React + TypeScript + Vite（手機優先）  → port 5173
└── web-store/        店家端網頁：React + TypeScript + Vite（平板/電腦） → port 5174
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

1. **現場排隊**：店家 30 分鐘內有手動設定 → 用店家的數字；否則用**最近 30 分鐘內**最近 5 筆學生回報的平均（只填人數的話，1 人 ≈ 1 分鐘）。
2. **預購單**：還沒做好的預購單數 × 每單製作分鐘。
3. 預估等待 = 1 + 2，然後換成顏色：**< 10 分綠色、10–20 分黃色、> 20 分紅色**。

這些數字全部都在 `backend/app/config.py`，可以自己調。

---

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

1. 學生端點「指南咖哩」→ 回報「排隊 25 人」→ 獲得 5 點，顏色變紅（約 25 分鐘）
2. 店家端選「指南咖哩」→ 按「5 分」→ 學生端重新整理，變回綠色（來源：店家提供）
3. 學生端展開「菜單 / 預先點餐」→ 點餐 → 店家端看板出現訂單 → 按「開始製作」→「做好了」→ 學生端顯示「🔔 可以取餐了」
4. 學生端右上「⭐ 我的點數」查看點數

### 其他常用指令

```bash
npm run typecheck   # 只檢查 TypeScript 型別
npm run build       # 打包成正式版（輸出到 dist/）
```

### 改後端網址（例如用手機測試）

前端預設連 `http://localhost:8000`。要改的話，在 `web-student/` 或 `web-store/` 裡把 `.env.example` 複製成 `.env`，修改 `VITE_API_BASE_URL`，再重新 `npm run dev`。

用手機測試（手機和電腦連同一個 Wi-Fi）：

```bash
# 後端：讓區網裡的其他裝置也能連
uvicorn app.main:app --reload --host 0.0.0.0
# 學生端：.env 設 VITE_API_BASE_URL=http://<電腦的區網IP>:8000，然後
npm run dev -- --host
# 後端還要允許這個來源（CORS），例如：
CORS_ORIGINS=http://<電腦的區網IP>:5173 uvicorn app.main:app --reload --host 0.0.0.0
```

---

## 主要 API

| 方法 | 網址 | 用途 |
| --- | --- | --- |
| GET | `/stores?q=&category=&crowd=&max_wait=&sort=wait` | 店家列表（搜尋、篩選、依等待排序） |
| GET | `/categories` | 所有類別 |
| GET | `/stores/{id}` | 店家詳細 + 最近回報 |
| GET | `/stores/{id}/menu` | 菜單 |
| GET | `/stores/{id}/reports` | 最近 30 分鐘的回報 |
| POST | `/stores/{id}/reports` | 學生回報排隊（賺點數） |
| GET | `/students/{student_id}/points` | 點數餘額與紀錄 |
| POST | `/orders` | 預先點餐 |
| GET | `/orders/{id}` | 查訂單狀態 |
| PATCH | `/store/{id}/open` | 店家開關營業 |
| PATCH | `/store/{id}/crowd` | 店家手動設定等待分鐘（`null` = 清除） |
| GET | `/store/{id}/orders` | 店家看預購訂單 |
| PATCH | `/store/{id}/orders/{order_id}/status` | 更新訂單狀態（pending → preparing → ready → picked_up） |

## Suggestions（建議）

1. 與其讓使用者回報排隊人數，不如讓使用者回報**預估時間準不準**：實際比預估早或晚了幾分鐘。

## TODO（之後的階段）

- [ ] 學校 Google 帳號登入（限 @nccu.edu.tw），用登入資訊取代手動輸入的學號
- [ ] 店家帳號登入，只能管理自己的店
- [ ] 點數折抵流程（扣點）、防止灌水回報的更多規則
- [ ] 地圖（後端已經存了每家店的經緯度 `latitude` / `longitude`）
- [ ] 用 WebSocket 或推播取代 polling，餐點做好主動通知
