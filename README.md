# Queueless: NCCU Lunch Crowd Distribution

**English** | [繁體中文](README.zh-TW.md)

Everyone queuing at the same stall at 12:00? Queueless lets NCCU students **check which stalls are less crowded before they go**. It works like McDonald's: **the system takes every order**.

- 🧾 **Online orders and walk-in counter orders share one queue**: each shop gets **one pickup-number sequence per day** (001, 002, …), whether the order came from a student's phone or the counter
- 🟢🟡🔴 Each shop's traffic light comes **only from that number queue**: unfinished orders × minutes per order (under 10 min green, 10–20 yellow, over 20 red). Students no longer report queue lengths
- 📱 After ordering, a student sees **their number, how many orders are ahead, and an estimated ready time**. Toasts slide down in two stages: a yellow **Order accepted — preparing** when the shop starts making it, then a red **Your order is ready!** when it is done (the tab title also changes). Tapping the toast opens the order
- 📋 The **My orders** strip on the home screen appears **only while an order is still in progress** (placed / preparing / ready, or picked up but waiting for feedback). After pickup, once the student has given early/late feedback or tapped Skip — or 30 minutes have passed — it leaves the home screen. The full list is under **☰ → Orders**: active orders on top, **Order history** below
- ⏱ After pickup, students say whether it felt **earlier, on time, or later than estimated**, then pick **how many minutes** from a dropdown (1–10, 15, 20, 25, 30). They can also tap **Skip** if they do not want to report; skipped answers are ignored by calibration. This calibrates the shop's ready-time estimates and gives the shop accuracy stats. It **never changes the traffic light**
- ⭐ Points: +5 per picked-up order that has a mobile number, +3 for the early/late feedback (once per order). 15 points = NT$5 off. Points and “my orders” are keyed by phone. The **☰** menu in the header has **Account** (name and mobile, editable or clearable), **Points**, and **Orders**
- 🌙 The student app has **Light / Dark / System** appearance under ⚙️ (saved in the browser; default follows the device). The store app stays light
- 📊 **Shop reports** (`#reports`): today / this month / this year (or pick a day, month, year): orders, revenue, cost, profit and margin, a revenue chart (by hour / day / month), a **pie chart of each item's share** (toggle revenue / quantity / profit; tiny slices are grouped as Other), a sortable per-item table, and CSV export in the browser. Each menu item can have a **unit cost** (`#costs`); items without a cost still count toward revenue but are left out of profit (and out of the profit pie) and flagged "No cost set". Only **picked-up** orders count. 🔒 This data stays in the shop's own database and is never sent to Queueless; costs are never exposed by the student API
- 🏪 Shops use a **counter screen** (tap menu items → create order → read out the number), an **order board** (online and counter orders mixed, number first, source badge), and a projectable **calling screen** (叫號). They can also pause ordering and set minutes per order
- 🌐 Both apps (and the calling screen) are **bilingual (繁體中文 / English)**: tap the ⚙️ gear in the header. The choice is saved in the browser; the first visit follows the browser language (zh-TW otherwise). Shop and menu names stay in Chinese. Students identify themselves with **name + Taiwan mobile number** (not a student ID)

> ⚠️ Locally (`python demo.py`) there is **no login**: students type their **name and Taiwan mobile number** (09xxxxxxxx) and stores pick themselves from a list. The store board shows the name and a masked number (e.g. 0912-***-678).
> When deployed with Supabase, **NCCU Google sign-in** (@g.nccu.edu.tw only) turns on: students order and see points with their school account, and each store can only be managed by its owner (school account or regular Gmail) (see "Deploying").
> Shop names and locations in `seed.py` are **real NCCU-area businesses**. Menu items follow published menus where we could find them; **some prices are demo estimates**. Orders, queues and feedback are **made-up sample data** for demos, not real wait times. Queue and report orders are **not** attached to the classroom demo student (陳小美 / 0912-345-678), so a fresh seed leaves that number with 0 orders and 0 points.

---

## Project structure (three parts)

```
queueless/
├── demo.py           One command to start everything for a demo (macOS / Linux / Windows; see DEMO.md)
├── DEMO.md           4–5 minute classroom demo script (Traditional Chinese)
├── render.yaml       Render deploy config for the backend (see "Deploying")
├── backend/          Backend: Python + FastAPI + SQLite locally / PostgreSQL when deployed (all data and logic live here)
│   ├── app/
│   │   ├── main.py        Entry point: creates the FastAPI app, sets up CORS, mounts routers
│   │   ├── config.py      Every tunable number (crowd thresholds, default prep minutes, points, feedback calibration)
│   │   ├── database.py    SQLite database connection
│   │   ├── models.py      Tables & API schemas (stores, menus, orders, order feedback, points)
│   │   ├── services.py    Business logic: pickup numbers, wait estimate, traffic light, ETA, points
│   │   ├── reports.py     Shop sales reports (day / month / year totals, items, series)
│   │   └── routers/
│   │       ├── student.py Student-side API
│   │       └── store.py   Store-side API (counter, board, costs, reports)
│   ├── seed.py            Sample data (13 real NCCU-area shops, with demo menus/orders and costs)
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
2. **Minutes per order**: the shop's own setting (default `DEFAULT_PREP_MINUTES` in `config.py`). Once the shop has at least 3 recent orders with real timestamps (start → done), the setting is averaged with the median actual prep time, kept within 0.5–2× the setting.
3. **Shop wait = 1 × 2**, mapped to a color: **under 10 min green, 10–20 yellow, over 20 red**. Only the number queue is used. Student feedback is never an input to the traffic light.
4. **One order**: orders ahead = unfinished orders placed before it; minutes left ≈ (orders ahead + this one) × minutes per order (less if it is already being prepared).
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
7. Store app → 「📊 營業報表」: today's / this month's / this year's orders, revenue, cost and profit, a bar chart, a **pie chart of item share**, and CSV export. 「💲 成本設定」 is next to it. All of this stays on the shop's own machine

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

## Deploying (free tiers)

| Part | Service | Notes |
| --- | --- | --- |
| Database | [Supabase](https://supabase.com) (PostgreSQL) | Free projects pause after 7 days without activity; resume them from the dashboard |
| Backend | [Render](https://render.com) free web service | Sleeps after 15 min idle; the first request then takes about a minute. Open the site before a demo |
| Frontends | [Vercel](https://vercel.com) | One project per app |

Locally nothing changes: without `DATABASE_URL` the backend keeps using SQLite.

1. **Supabase**: create a project. Under **Connect**, copy the **Session pooler** connection string (`postgresql://...`, port 5432). Render cannot reach the direct connection, which is IPv6 only.
2. **Load sample data** into it once, from `backend/` with the venv active (⚠️ wipes that database):
   ```bash
   DATABASE_URL="postgresql://..." python seed.py
   ```
3. **Render**: New → Blueprint → pick this repo. `render.yaml` creates `queueless-api`. Fill in `DATABASE_URL` (step 1). Leave `CORS_ORIGINS` for step 5.
4. **Vercel**: import the repo twice, with **Root Directory** `web-student` and then `web-store`. In each, set the environment variable `VITE_API_BASE_URL` to the Render URL (e.g. `https://queueless-api.onrender.com`).
5. Back on Render, set `CORS_ORIGINS` to both Vercel URLs, comma-separated (e.g. `https://queueless-student.vercel.app,https://queueless-store.vercel.app`).

Never commit connection strings: they go in the services' dashboards only.

### NCCU Google sign-in

Sign-in turns on when the backend has `SUPABASE_URL` and the frontends have `VITE_SUPABASE_URL` + `VITE_SUPABASE_ANON_KEY`. Leave them empty and everything works without login, as it does locally.

- The store list (traffic lights) and the calling screen stay public.
- Students sign in to order, confirm pickup, give feedback and see points. Their name and email come from the Google account, so there is no name or phone form.
- A store can only be managed by the account in its `owner_email` column. Owners can use a school account or any regular Google account (e.g. Gmail); a non-school account can sign in only once it is set as a store owner, and it cannot order online. The counter can still take an optional phone number for walk-in customers.

One-time setup (about 15 minutes):

1. **Google Cloud Console** → APIs & Services:
   - **OAuth consent screen** (Google Auth Platform → Audience): user type **External** (Internal would block shop owners' Gmail accounts), then **Publish app**. While it is in "Testing", only listed test users can sign in. The email and profile scopes need no Google review.
   - **Credentials** → Create OAuth client ID → Web application. Authorized redirect URI: `https://<project-ref>.supabase.co/auth/v1/callback` (shown on Supabase's Google provider page).
2. **Supabase** → Authentication → Sign In / Providers → **Google**: enable it and paste the client ID and secret.
3. **Supabase** → Authentication → URL Configuration: set **Site URL** to the student app's Vercel URL, and add both Vercel URLs to **Redirect URLs** (add `http://localhost:5173` and `http://localhost:5174` too to test locally).
4. **Render**: set `SUPABASE_URL` to `https://<project-ref>.supabase.co`.
5. **Vercel** (both projects): set `VITE_SUPABASE_URL` (same URL) and `VITE_SUPABASE_ANON_KEY` (Supabase → Project Settings → API Keys, the anon / publishable key), then redeploy.

The backend checks sign-ins with the project's public JWT signing keys, which new Supabase projects use by default. An older project still on the legacy JWT secret must first switch under Project Settings → JWT Keys.

**Making someone a store owner**: Supabase → Table Editor → `store` → type their Google account email (`@g.nccu.edu.tw` or Gmail) into that row's `owner_email`. One account can own several stores; clear the cell to remove access. After signing in, the store app only lists that account's stores.

### Testing sign-in on your own computer

`python demo.py` never needs login. To try the real sign-in against the team's Supabase project, ask the project admin for the values **privately** (never post them in a group chat or commit them), then:

1. `backend/.env`:
   ```
   DATABASE_URL=postgresql://...     # Supabase → Connect → Session pooler
   SUPABASE_URL=https://<project-ref>.supabase.co
   ```
   Start the backend from `backend/` with the venv active:
   ```bash
   uvicorn app.main:app --reload --env-file .env
   ```
2. `web-student/.env.supabase` and `web-store/.env.supabase` (same content in both):
   ```
   VITE_API_BASE_URL=http://localhost:8000
   VITE_SUPABASE_URL=https://<project-ref>.supabase.co
   VITE_SUPABASE_ANON_KEY=sb_publishable_...
   ```
   Start each app with `npm run dev -- --mode supabase`. Plain `npm run dev` ignores this file, so `demo.py` stays login-free.
3. Open <http://localhost:5173>, then ⚙️ → sign in. For the store app (<http://localhost:5174>), ask the admin to put your email in a store's `owner_email`.

All three files are git-ignored.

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
| GET | `/me/points`, `/me/orders` | With sign-in on: the signed-in student's points and recent orders |
| GET | `/me/stores` | With sign-in on: stores whose `owner_email` is the signed-in account |
| GET | `/store/{id}` | Store admin view (+ estimate accuracy stats) |
| PATCH | `/store/{id}/open` | Pause / resume ordering |
| PATCH | `/store/{id}/prep` | Set minutes per order |
| GET | `/store/{id}/menu` | Shop-side menu including `unit_cost` (the student `/stores/{id}/menu` never includes cost) |
| PATCH | `/store/{id}/menu/{item_id}/cost` | Set or clear an item's unit cost: `{"unit_cost": 58}` / `{"unit_cost": null}` |
| GET | `/store/{id}/report?period=day\|month\|year&date=` | Revenue / cost / profit report (`date` = `YYYY-MM-DD` / `YYYY-MM` / `YYYY`, default = current) |
| GET | `/store/{id}/orders` | Store order board (online + counter) |
| POST | `/store/{id}/orders` | Counter order (name and mobile both optional; points accrue if a mobile number is given) |
| PATCH | `/store/{id}/orders/{order_id}/status` | Update order status (pending → preparing → ready → picked_up). Pickup can also be confirmed by the student. Points go to the phone owner either way. |

## Suggestions

1. ✅ **Adopted (v0.2):** Instead of asking users to report how many people are in line, ask them whether **the estimated wait was accurate**: how many minutes earlier or later than the estimate they actually got their food. Queue reports are gone. The system now takes every order (online + counter, one number sequence per shop), the traffic light comes only from that queue, and the early/late feedback calibrates ready-time estimates and shows as accuracy stats for the shop.

## TODO (later phases)

- [x] School Google account login (@g.nccu.edu.tw only), replacing the typed name and mobile number (when deployed with Supabase)
- [x] Store account login, each store manages only its own stall (`owner_email`)
- [ ] Point redemption flow (deducting points)
- [ ] Map (the backend already stores each stall's `latitude` / `longitude`)
- [ ] Replace polling with WebSocket or push notifications to announce ready orders
- [ ] Cancel / refund an order; mark menu items sold out from the store app
