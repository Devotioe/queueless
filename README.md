# Queueless: NCCU Lunch Crowd Distribution

**English** | [繁體中文](README.zh-TW.md)

Everyone queuing at the same stall at 12:00? Queueless lets NCCU students **check which stalls are less crowded before they queue**:

- 🟢🟡🔴 Each stall shows a traffic-light crowd level (based on the estimated wait in minutes)
- 📣 Students spend 10 seconds **reporting the queue** (people in line / minutes left / ticket number) and **earn points** for it (15 points = NT$5 off)
- 🏪 Stores can set their own current wait time and open or close ordering
- 🧾 Students can also **pre-order** and pick up when the food is ready (secondary feature)

> ⚠️ This is an MVP (minimum viable product) with **no login**: students type their student ID and stores pick themselves from a list.
> School Google account login comes later (see TODO below).

---

## Project structure (three parts)

```
queueless/
├── backend/          Backend: Python + FastAPI + SQLite (all data and logic live here)
│   ├── app/
│   │   ├── main.py        Entry point: creates the FastAPI app, sets up CORS, mounts routers
│   │   ├── config.py      Every tunable number (crowd thresholds, report lifetime, point rules)
│   │   ├── database.py    SQLite database connection
│   │   ├── models.py      Tables & API schemas (stores, reports, points, menus, orders)
│   │   ├── services.py    Business logic: wait estimation, crowd color, points
│   │   └── routers/
│   │       ├── student.py Student-side API
│   │       └── store.py   Store-side API
│   ├── seed.py            Sample data (5 stalls around NCCU)
│   └── requirements.txt   Python dependencies
├── web-student/      Student web app: React + TypeScript + Vite (mobile first)  → port 5173
└── web-store/        Store web app: React + TypeScript + Vite (tablet/desktop)  → port 5174
```

## How the three parts talk to each other

```
 Student's phone browser              Store's tablet/computer
 web-student (5173)                   web-store (5174)
        │   HTTP + JSON (fetch)              │
        └──────────────┬─────────────────────┘
                       ▼
              backend (FastAPI, 8000)
                       │ SQLModel
                       ▼
               SQLite: queueless.db
```

- Neither frontend **touches the database directly**; they only call the backend API with `fetch()` (a URL plus JSON).
- The backend validates data, calculates wait times, saves to the database, and returns results as JSON.
- The frontends re-ask the backend every few seconds (**polling**), so the screen updates on its own.
- Because the frontends (5173/5174) and the backend (8000) are on different origins, the backend configures **CORS** to allow them.

### How is the wait estimated? (`backend/app/services.py`)

1. **Queue on site**: if the store set a wait manually in the last 30 minutes, that number is used; otherwise the average of the 5 newest student reports from **the last 30 minutes** (if only a head count is given, 1 person ≈ 1 minute).
2. **Pre-orders**: unfinished pre-orders × prep minutes per order.
3. Estimated wait = 1 + 2, then mapped to a color: **under 10 min green, 10–20 yellow, over 20 red**.

All of these numbers live in `backend/app/config.py` and can be tuned.

---

## First run (step by step)

### 0. Prerequisites

| Tool | Used for | Check with |
| --- | --- | --- |
| Python 3.10+ | Backend | `python3 --version` |
| Node.js 20+ (includes npm) | Frontends | `node --version`, `npm --version` |

No Node.js? Download the LTS installer from <https://nodejs.org>, or use Homebrew: `brew install node`.

Open **3 terminal windows**: one each for the backend, the student app and the store app.

### 1. Backend (terminal 1)

```bash
cd backend
python3 -m venv .venv            # Create a virtual environment (once)
source .venv/bin/activate        # Activate it (every new terminal; you'll see (.venv) in the prompt)
pip install -r requirements.txt  # Install packages (once, or when requirements.txt changes)
python seed.py                   # Load sample data (⚠️ wipes the database)
uvicorn app.main:app --reload    # Start! Restarts automatically when code changes
```

Open <http://localhost:8000/docs> for the **auto-generated API docs**; every endpoint has a "Try it out" button, which is great for learning backend work.

### 2. Student app (terminal 2)

```bash
cd web-student
npm install      # once
npm run dev
```

Open <http://localhost:5173>

### 3. Store app (terminal 3)

```bash
cd web-store
npm install      # once
npm run dev
```

Open <http://localhost:5174> and pick a store in the top-right corner.

### Try the full flow

1. In the student app, open 「指南咖哩」 → report "25 people in line" → earn 5 points; the color turns red (about 25 minutes)
2. In the store app, pick 「指南咖哩」 → press 「5 分」 → refresh the student app; it's green again (source: store)
3. In the student app, expand 「菜單 / 預先點餐」 → place an order → the order appears on the store board → press 「開始製作」 → 「做好了」 → the student app shows 「🔔 可以取餐了」
4. Check points via 「⭐ 我的點數」 in the top right of the student app

(The UI text is in Traditional Chinese.)

### Other useful commands

```bash
npm run typecheck   # TypeScript type check only
npm run build       # Production build (output in dist/)
```

### Changing the backend URL (e.g. testing on a phone)

The frontends connect to `http://localhost:8000` by default. To change it, copy `.env.example` to `.env` in `web-student/` or `web-store/`, edit `VITE_API_BASE_URL`, and rerun `npm run dev`.

Testing on a phone (phone and computer on the same Wi-Fi):

```bash
# Backend: let other devices on the LAN connect
uvicorn app.main:app --reload --host 0.0.0.0
# Student app: set VITE_API_BASE_URL=http://<computer's LAN IP>:8000 in .env, then
npm run dev -- --host
# The backend must also allow that origin (CORS), for example:
CORS_ORIGINS=http://<computer's LAN IP>:5173 uvicorn app.main:app --reload --host 0.0.0.0
```

---

## Main API

| Method | URL | Purpose |
| --- | --- | --- |
| GET | `/stores?q=&category=&crowd=&max_wait=&sort=wait` | Store list (search, filter, sort by wait) |
| GET | `/categories` | All categories |
| GET | `/stores/{id}` | Store details + recent reports |
| GET | `/stores/{id}/menu` | Menu |
| GET | `/stores/{id}/reports` | Reports from the last 30 minutes |
| POST | `/stores/{id}/reports` | Student queue report (earns points) |
| GET | `/students/{student_id}/points` | Point balance and history |
| POST | `/orders` | Place a pre-order |
| GET | `/orders/{id}` | Order status |
| PATCH | `/store/{id}/open` | Store opens/closes ordering |
| PATCH | `/store/{id}/crowd` | Store sets wait minutes manually (`null` = clear) |
| GET | `/store/{id}/orders` | Store views pre-orders |
| PATCH | `/store/{id}/orders/{order_id}/status` | Update order status (pending → preparing → ready → picked_up) |

## Suggestions

1. Instead of asking users to report how many people are in line, ask them whether **the estimated wait was accurate**: how many minutes earlier or later than the estimate they actually got their food.

## TODO (later phases)

- [ ] School Google account login (@nccu.edu.tw only), replacing the typed student ID
- [ ] Store account login, each store manages only its own stall
- [ ] Point redemption flow (deducting points) and more anti-spam rules for reports
- [ ] Map (the backend already stores each stall's `latitude` / `longitude`)
- [ ] Replace polling with WebSocket or push notifications to announce ready orders
