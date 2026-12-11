# Queueless: NCCU Lunch Crowd Distribution

**English** | [繁體中文](README.zh-TW.md)

Everyone queuing at the same stall at 12:00? Queueless lets NCCU students **check which stalls are less crowded before they go**. It works like McDonald's: **the system takes every order**.

- 🧾 **Online orders and walk-in counter orders share one queue**: each shop gets **one pickup-number sequence per day** (001, 002, …), whether the order came from a student's phone or the counter
- 🟢🟡🔴 Each shop's traffic light comes **only from that number queue**: the **system estimate** = the sum, over the unfinished orders, of each order's item prep times × quantity (under 10 min green, 10–20 yellow, over 20 red). Students no longer report queue lengths
- 📱 After ordering, a student sees **their number, how many orders are ahead, and an estimated ready time**. Toasts slide down in two stages: a yellow **Order accepted — preparing** when the shop starts making it, then a red **Your order is ready!** when it is done (the tab title also changes). Tapping the toast opens the order
- 📋 The **My orders** strip on the home screen appears **only while an order is still in progress** (placed / preparing / ready, or picked up but waiting for feedback). After pickup, once the student has given early/late feedback or tapped Skip — or 30 minutes have passed — it leaves the home screen. The full list is under **☰ → Orders**: active orders on top, **Order history** below
- ⏱ After pickup, students say whether it felt **earlier, on time, or later than estimated**, then pick **how many minutes** from a dropdown (1–10, 15, 20, 25, 30). They can also tap **Skip** if they do not want to report; skipped answers are ignored by calibration. This calibrates the shop's ready-time estimates and gives the shop accuracy stats. It **never changes the traffic light**
- ⭐ Points: +5 per picked-up order that has a mobile number, +3 for the early/late feedback (once per order). 15 points = NT$5 off. Points and “my orders” are keyed by phone. The **☰** menu in the header has **Account** (name and mobile, editable or clearable), **Points**, and **Orders**
- 🌙 The student app has **Light / Dark / System** appearance under ⚙️ (saved in the browser; default follows the device). The store app stays light
- 📊 **Shop reports** (`#reports`): today / this month / this year (or pick a day, month, year): orders, revenue, cost, profit and margin, a revenue chart (by hour / day / month), a **pie chart of each item's share** (toggle revenue / quantity / profit; tiny slices are grouped as Other), a sortable per-item table, and CSV export in the browser. Each menu item can have a **unit cost** (`#costs`); items without a cost still count toward revenue but are left out of profit (and out of the profit pie) and flagged "No cost set". Only **picked-up** orders count. 🔒 This data stays in the shop's own database and is never sent to Queueless; costs are never exposed by the student API
- ⏲️ **Item prep time** (「⚙️ 品項設定」, same page as costs): each menu item can have a **default prep time** in minutes per serving, which becomes the basis for wait and ready-time estimates (see below). Next to it the page shows the item's **30-day average actual prep time per serving**, measured from when the shop accepts and starts the order (`started_at`) to 「做好了」 (`ready_at`), with the number of orders it is based on, and a **「套用平均」** button that rounds the average and copies it into the default. An order's time is split across its servings, so the average is per serving. There is **no shop-level "minutes per order" setting** any more
- 🗺️ **Store map** (student app, **☰ List / 🗺️ Map** toggle on the home screen, or open `#map`): a [Leaflet](https://leafletjs.com/) map whose basemap is **OpenFreeMap**'s free vector map (drawn with MapLibre GL, no API key), fitted to all shops around 指南路二段 and the NCCU campus. Each marker is coloured by the shop's traffic light (green / yellow / red, grey = closed). Shops that share coordinates (安九食堂 ×3, 集英樓 ×2), or that would overlap at the current zoom, share one marker showing a small dot per shop; tapping it opens a popup listing each shop with its building, wait (system estimate) and crowd label, and a **Menu & order** button that opens that shop. Zooming in splits groups back into single shops. **📍 My location** shows where you are (asks the browser for location permission). The basemap is based on OpenFreeMap's clean "positron" style, adjusted to show **Chinese-only place and road labels** (slightly larger) with soft Google-Maps-like colours (pale green parks, soft blue water). Dark mode uses a **dark version of the same style** rather than a colour filter. Markers have a white ring and soft shadow, and popups are rounded cards. Search and filters also apply to the map. The basemap is loaded from the internet, so the map needs a network connection (the rest of the demo works offline)
- 🏪 Shops use a **counter screen** (tap menu items → create order → read out the number), an **order board** (online and counter orders mixed, number first, source badge), and a projectable **calling screen** (叫號). They can also pause ordering
- 🌐 Both apps (and the calling screen) are **bilingual (繁體中文 / English)**: tap the ⚙️ gear in the header. The choice is saved in the browser; the first visit follows the browser language (zh-TW otherwise). Shop and menu names stay in Chinese. Students identify themselves with **name + Taiwan mobile number** (not a student ID)

> ⚠️ This is an MVP (minimum viable product) with **no login**: students type their **name and Taiwan mobile number** (09xxxxxxxx) and stores pick themselves from a list. The store board shows the name and a masked number (e.g. 0912-***-678).
> School Google account login comes later (see TODO below).
> Shop names and locations in `seed.py` are **real NCCU-area businesses**. Menu items follow published menus where we could find them; **some prices are demo estimates**. Orders, queues and feedback are **made-up sample data** for demos, not real wait times. Queue and report orders are **not** attached to the classroom demo student (陳小美 / 0912-345-678), so a fresh seed leaves that number with 0 orders and 0 points.

---

## Project structure (three parts)

```
queueless/
├── demo.py           One command to start everything for a demo (macOS / Linux / Windows; see DEMO.md)
├── DEMO.md           4–5 minute classroom demo script (Traditional Chinese)
├── backend/          Backend: Python + FastAPI + SQLite (all data and logic live here)
│   ├── app/
│   │   ├── main.py        Entry point: creates the FastAPI app, sets up CORS, mounts routers
│   │   ├── config.py      Every tunable number (crowd thresholds, fallback item prep minutes, points, feedback calibration)
│   │   ├── database.py    SQLite database connection
│   │   ├── models.py      Tables & API schemas (stores, menus, orders, order feedback, points)
│   │   ├── services.py    Business logic: pickup numbers, wait estimate, traffic light, ETA, points
│   │   ├── reports.py     Shop sales reports (day / month / year totals, items, series)
│   │   └── routers/
│   │       ├── student.py Student-side API
│   │       └── store.py   Store-side API (counter, board, item settings, reports)
│   ├── seed.py            Sample data (19 real NCCU-area shops, with demo menus/orders, costs and item prep times)
│   └── requirements.txt   Python dependencies
├── web-student/      Student web app: React + TypeScript + Vite (mobile first)  → port 5173
└── web-store/        Store web app: React + TypeScript + Vite (tablet/desktop)  → port 5174
                      (#counter / #board / #calling / #reports / #costs,
                      e.g. http://localhost:5174/?store=6#calling)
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

1. **Queue**: the shop's unfinished orders (ordered + preparing), **online and counter together**.
2. **Prep minutes of one order** = Σ (item prep time × quantity) over the order's lines.
   - **System estimate**: an item's prep time = its **default prep time** set by the shop (「⚙️ 品項設定」) → if not set, the item's **30-day average** actual prep time → if neither exists, **5 min** (`FALLBACK_ITEM_PREP_MINUTES`).
   - **Past actual average**: an item's prep time = its **30-day average** → if none, its default prep time → if neither exists, 5 min.
   - An order that is already being prepared has the elapsed time since it started subtracted (at least 1 min remains).
3. **Shop wait (system estimate) = the sum of 2 over the unfinished orders**, mapped to a color: **under 10 min green, 10–20 yellow, over 20 red**. The shop dashboard and calling screen show both the **system estimate** and the **past actual average** (the same sum using the past averages). The traffic light and the student side use the system estimate. Student feedback is never an input to the traffic light.
4. **One order**: orders ahead = unfinished orders placed before it; minutes left ≈ the remaining prep minutes of the orders ahead + this order's own remaining prep minutes, plus the feedback calibration.
5. **Early/late feedback calibration**: once a shop has at least 3 recent feedback entries, the median "earlier/later by N minutes" shifts the **ready-time estimate of individual orders** (capped at ±10 min). The shop's traffic light is unchanged.

All of these numbers live in `backend/app/config.py` and can be tuned.

---

## Quick start (one command)

The same command works on **macOS, Linux and Windows**. It needs Python 3.10+ and Node.js 18+ (nothing else to install). Run it from the project folder:

```bash
python demo.py              # reset sample data, start backend + both apps (Ctrl+C stops all)
python demo.py --keep-data  # keep the existing database
python demo.py --lan        # also reachable from phones on the same Wi-Fi
```

If your Mac has no `python` command, use `python3 demo.py` instead. The first run installs packages automatically (internet needed), and the student page opens in your default browser. See [DEMO.md](DEMO.md) for the classroom demo script.

## First run (step by step)

### 0. Prerequisites

| Tool | Used for | Check with |
| --- | --- | --- |
| Python 3.10+ | Backend | `python3 --version` |
| Node.js 18+ (includes npm) | Frontends | `node --version`, `npm --version` |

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

1. Student app: open 「大隻佬食堂」 → add 牛肉麵 → enter a name and mobile number (e.g. 陳小美 / 0912-345-678) → place the order → you get a pickup number, orders ahead and a ready time
2. Store app (pick 「大隻佬食堂」 top right) → 「🧾 櫃台點餐」: tap a few items → create order → a big number appears for the walk-in customer (the next number after yours)
3. 「📋 訂單看板」: online and counter orders are in one queue. Press 「開始製作」 → 「做好了（叫號）」 on the earlier orders; the student's "orders ahead" goes down
4. Press 「開始製作」 on the student's order → a yellow **Order accepted — preparing** toast slides down. Then press 「做好了（叫號）」 → it is replaced by a red **Your order is ready!** toast (auto-dismisses after about 6 seconds). The order page shows a yellow banner and a 「我已取餐」 button, and the number appears on 「📣 叫號螢幕」. Either the student or the store can press 「我已取餐 / 已取餐」 (whichever is first counts) → +5 points if a mobile number was given. The number then leaves the calling screen.
5. On the student's order page, choose 晚 (or 早 / 準時), pick minutes from the dropdown if needed, then 送出 → +3 points; or tap 不回報 to skip. The store sees updated accuracy stats (skipped answers are ignored). After feedback or Skip, the order leaves the home screen and appears under ☰ → Orders in **Order history**
6. Tap ⚙️ in either app to switch between 繁體中文 and English. In the student app, ⚙️ also has Light / Dark / System appearance
7. Store app → 「📊 營業報表」: today's / this month's / this year's orders, revenue, cost and profit, a bar chart, a **pie chart of item share**, and CSV export. 「⚙️ 品項設定」 is next to it: unit cost, plus a **default prep time** per item and its **30-day average actual prep time** (accepted/started → done) with a 「套用平均」 button. All of this stays on the shop's own machine

### Other useful commands

```bash
npm run typecheck   # TypeScript type check only
npm run build       # Production build (output in dist/)
```

### Changing the backend URL (e.g. testing on a phone)

By default the frontends call port 8000 on the same host the page was opened from (`localhost` on your computer, or the computer's LAN IP on a phone). To override it, copy `.env.example` to `.env` in `web-student/` or `web-store/`, edit `VITE_API_BASE_URL`, and rerun `npm run dev`.

Testing on a phone (same Wi-Fi): run `python demo.py --lan` and open the URLs it prints. The backend already allows private LAN origins (192.168.x.x / 10.x.x.x / 172.16–31.x.x) on ports 5173/5174 for CORS.

> Upgrading from the old version (student queue reports)? The database format changed: run `python seed.py` (or `python demo.py`) once to rebuild it.

---

## Main API

| Method | URL | Purpose |
| --- | --- | --- |
| GET | `/stores?q=&category=&crowd=&max_wait=&sort=wait` | Store list (search, filter, sort by wait) |
| GET | `/categories` | All categories |
| GET | `/stores/{id}` | Store details + numbers now being called |
| GET | `/stores/{id}/menu` | Menu |
| GET | `/stores/{id}/calling` | Calling screen data (preparing / ready numbers) |
| POST | `/orders` | Student online order (name + mobile required) → pickup number, orders ahead, ETA |
| GET | `/orders/{id}` | Order status (number, orders ahead, ETA, ready) |
| POST | `/orders/{id}/pickup` | Student confirms pickup (store can also mark it picked up on the board) |
| POST | `/orders/{id}/feedback` | After pickup: `{"delta_minutes": -2}` = 2 min earlier than estimated (once per order, +3 points). Or `{"skipped": true}` to skip (no points, ignored by calibration) |
| GET | `/customers/{phone}/points` | Point balance and history (keyed by mobile number) |
| GET | `/customers/{phone}/orders` | That customer's recent orders |
| GET | `/store/{id}` | Store admin view (+ estimate accuracy stats) |
| PATCH | `/store/{id}/open` | Pause / resume ordering |
| GET | `/store/{id}/menu` | Shop-side menu including `unit_cost`, `default_prep_minutes`, and `avg_prep_minutes_30d` + `prep_sample_count` (the student `/stores/{id}/menu` never includes these) |
| PATCH | `/store/{id}/menu/{item_id}/cost` | Set or clear an item's unit cost: `{"unit_cost": 58}` / `{"unit_cost": null}` |
| PATCH | `/store/{id}/menu/{item_id}/prep` | Set or clear an item's default prep time in minutes (1–120): `{"default_prep_minutes": 4}` / `{"default_prep_minutes": null}` |
| GET | `/store/{id}/report?period=day\|month\|year&date=` | Revenue / cost / profit report (`date` = `YYYY-MM-DD` / `YYYY-MM` / `YYYY`, default = current) |
| GET | `/store/{id}/orders` | Store order board (online + counter) |
| POST | `/store/{id}/orders` | Counter order (name and mobile both optional; points accrue if a mobile number is given) |
| PATCH | `/store/{id}/orders/{order_id}/status` | Update order status (pending → preparing → ready → picked_up). Pickup can also be confirmed by the student. Points go to the phone owner either way. |

## Suggestions

1. ✅ **Adopted (v0.2):** Instead of asking users to report how many people are in line, ask them whether **the estimated wait was accurate**: how many minutes earlier or later than the estimate they actually got their food. Queue reports are gone. The system now takes every order (online + counter, one number sequence per shop), the traffic light comes only from that queue, and the early/late feedback calibrates ready-time estimates and shows as accuracy stats for the shop.

## TODO (later phases)

- [ ] School Google account login (@nccu.edu.tw only), replacing the typed name and mobile number
- [ ] Store account login, each store manages only its own stall
- [ ] Point redemption flow (deducting points)
- [x] Map (the backend already stores each stall's `latitude` / `longitude`) — student app list/map toggle, Leaflet + OpenFreeMap vector basemap (MapLibre GL)
- [ ] Replace polling with WebSocket or push notifications to announce ready orders
- [ ] Cancel / refund an order; mark menu items sold out from the store app
