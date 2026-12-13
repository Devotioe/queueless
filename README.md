# Queueless: NCCU Lunch Crowd Distribution

**English** | [繁體中文](README.zh-TW.md)

Everyone queuing at the same stall at 12:00? Queueless lets NCCU students **check which stalls are less crowded before they go**. It works like McDonald's: **the system takes every order**.

- 🧾 **Online orders and walk-in counter orders share one queue**: each shop gets **one pickup-number sequence per day** (001, 002, …), whether the order came from a student's phone or the counter
- 🟢🟡🔴 Each shop's traffic light comes **only from that number queue**: the **system estimate** = the sum, over the unfinished orders, of each order's item prep times × quantity (under 10 min green, 10–20 yellow, over 20 red). Students no longer report queue lengths
- 📱 After ordering, a student sees **their number, how many orders are ahead, and an estimated ready time**. Toasts slide down in two stages: a yellow **Order accepted — preparing** when the shop starts making it, then a red **Your order is ready!** when it is done (the tab title also changes). Tapping the toast opens the order
- 📋 The **My orders** strip on the home screen appears **only while an order is still in progress** (placed / preparing / ready, or picked up but waiting for feedback). After pickup, once the student has given early/late feedback or tapped Skip — or 30 minutes have passed — it leaves the home screen. The strip shows on the List / Map / AI picks tabs. The full list is under **Me → Orders**: active orders on top, **Order history** below
- ⏱ After pickup, students say whether it felt **earlier, on time, or later than estimated**, then pick **how many minutes** from a dropdown (1–10, 15, 20, 25, 30). They can also tap **Skip** if they do not want to report; skipped answers are ignored by calibration. This calibrates the shop's ready-time estimates and gives the shop accuracy stats. It **never changes the traffic light**
- ⭐ Points: +5 per picked-up order that has a mobile number, +3 for the early/late feedback (once per order). 15 points = NT$5 off. Points and “my orders” are keyed by phone. The **Me** tab (bottom right) has **Account** (name and mobile, editable or clearable), **Points**, and **Orders**
- 🌙 The student app has **Light / Dark / System** appearance on the **Me** tab (saved in the browser; default follows the device). The store app stays light
- 📊 **Shop reports** (`#reports`): today / this month / this year (or pick a day, month, year): orders, revenue, cost, profit and margin, a revenue chart (by hour / day / month), a **pie chart of each item's share** (toggle revenue / quantity / profit; tiny slices are grouped as Other), a sortable per-item table, and CSV export in the browser. Each menu item can have a **unit cost** (`#costs`); items without a cost still count toward revenue but are left out of profit (and out of the profit pie) and flagged "No cost set". Only **picked-up** orders count. 🔒 This data stays in the shop's own database and is never sent to Queueless; costs are never exposed by the student API
- ⏲️ **Item prep time** (「⚙️ 品項設定」, same page as costs): each menu item can have a **default prep time** in minutes per serving, which becomes the basis for wait and ready-time estimates (see below). Next to it the page shows the item's **30-day average actual prep time per serving**, measured from when the shop accepts and starts the order (`started_at`) to 「做好了」 (`ready_at`), with the number of orders it is based on, and a **「套用平均」** button that rounds the average and copies it into the default. An order's time is split across its servings, so the average is per serving. There is **no shop-level "minutes per order" setting** any more
- 🗺️ **Store map** (student app, the **Map** tab in the bottom bar, or open `#map`): a [Leaflet](https://leafletjs.com/) map whose basemap is **OpenFreeMap**'s free vector map (drawn with MapLibre GL, no API key), fitted to all shops around 指南路二段 and the NCCU campus. Each marker is coloured by the shop's traffic light (green / yellow / red, grey = closed). Shops that share coordinates (安九食堂 ×3, 集英樓 ×2), or that would overlap at the current zoom, share one marker showing a small dot per shop; tapping it opens a popup listing each shop with its building, wait (system estimate) and crowd label, and a **Menu & order** button that opens that shop. Zooming in splits groups back into single shops. **📍 My location** shows where you are (asks the browser for location permission). The basemap is based on OpenFreeMap's clean "positron" style, adjusted to show **Chinese-only place and road labels** (slightly larger) with soft Google-Maps-like colours (pale green parks, soft blue water). Dark mode uses a **dark version of the same style** rather than a colour filter. Markers have a white ring and soft shadow, and popups are rounded cards. Search and filters also apply to the map. The basemap is loaded from the internet, so the map needs a network connection (the rest of the demo works offline)
- 🏪 Shops use a **counter screen** (tap menu items → create order → read out the number), an **order board** (online and counter orders mixed, number first, source badge), and a projectable **calling screen** (叫號). They can also pause ordering
- 🧭 **Bottom tab bar** (student app): five tabs, fixed to the bottom with safe-area padding, SVG line icons and a highlighted active tab (light and dark): **Home** (default, `#home`, house icon), **List** (`#list`), **Map** (`#map`), **AI picks** (`#foryou`, a four-point sparkle icon), and **Me** (`#me`). The header is just the title: the old ☰ menu and ⚙️ settings now live on the **Me** tab (Account, Points, Orders with the order history, plus language and Light / Dark / System). The tab is in the URL hash, so reload, deep links and the browser Back button work (`#me/account`, `#me/points`, `#me/orders`, `#store/6?from=foryou`, `#order/12`), and Back from a shop or order returns to the tab you came from. The tab bar is hidden on the shop menu / checkout page
- 🏆 **Home · weekly popularity board** (the leftmost **Home** tab in the student app, the default screen, `#home`): a fun weekly podium. Switch between **Top 3 food** and **Top 3 drinks**. The podium shows 2 (silver), 1 (gold, tallest, with a crown) and 3 (bronze); above each block is a round plate with a large category emoji (there are no dish photos), and below it No.2 / No.1 / No.3, the shop, the item and "N servings". Tapping a place opens that shop. The summary card shows this week's servings for that kind, this week's orders and distinct students (orders that left a phone), plus "Resets next Monday at 12:00"; **See the full Top 10** opens `#home/top10?kind=food|drink`, and **Share this week's board** uses the phone share sheet (`navigator.share`), or copies the text and shows a toast where sharing isn't available. Ranking uses **real orders**: the quantity of each menu item in this week's orders that are *ready* or *picked up*. There is **no voting**. A week runs from Monday 12:00 (Asia/Taipei) to the next Monday 12:00, by order creation time. Drinks = every item of drink shops (龍角, 50嵐, 得正) plus drink-like items elsewhere by name (coffee, latte, milk tea, oolong tea…, e.g. the latte at 小廢墟咖啡館 or the oolong tea at 米樂); everything else is food. API: `GET /leaderboard?kind=food|drink&limit=10` (`backend/app/leaderboard.py`). In the sample data only 大隻佬食堂 has order history, so `backend/seed_leaderboard.py` adds picked-up demo orders for the current week across shops (fixed random seed, never under the demo student). It only adds them when this week has none yet, so `--keep-data` and the first start after a new week fill them in without duplicates. The List page is unchanged.
- ✨ **For you** (the **AI picks** tab, `GET /recommendations`): the rows below the AI box are a **rule-based weighted score, not an AI model and no LLM** — easy to explain in class. It uses your own order history (categories, items, price range), each shop's current wait (system estimate) and crowd level (closed shops are never recommended), distance (your location if the browser allows it, otherwise the NCCU main gate), and time of day (morning → brunch, afternoon → drinks, late → late-night food). Rows: **No wait right now**, **Like what you usually eat** (crowd spreading: if your usual shop is busy it suggests a similar shop that is much faster, e.g. “阿關麵店 is 28 min now; 大隻佬食堂 has 牛肉麵 too, only 8 min”), and **Try something new** (categories you have not tried). Each card has a one-line reason. With no order history it falls back to **popular + short wait** and says so. Formula below
- 🤖 **AI picks with OpenAI (optional)** (`POST /recommendations/ai`): at the top of the AI picks tab, the rule-based scorer picks candidate shops and OpenAI re-ranks them and writes a short friendly reason for each (short waits first, to spread the crowd). Students can also type a request such as 「想吃熱的、100 塊以內、不要排隊」. Only shops from the candidate list are accepted, results are cached, and with no key / an error / a timeout it silently falls back to the rule-based picks (labelled “Rule-based”). See “AI picks with OpenAI” below for setup and cost
- 🔐 **Accounts** (`/auth`): students sign up / log in with mobile + password (ordering, points and order history need a login; browsing, the map and recommendations stay public). Each **shop account** sees only its own shop in the store app; the calling screen stays public. Passwords are PBKDF2 hashes, sessions are bearer tokens.
- 🛠️ **Admin app** (`web-admin`, port 5762): **Overview** (today's orders, active orders, open shops, registered students, busiest shops), **Shops** (add / edit / open / hide from students) and **Accounts** (filter by role, create shop accounts, reset passwords, enable / disable, change role). Bilingual with Light / Dark / System.
- 🌐 Both apps (and the calling screen) are **bilingual (繁體中文 / English)**: tap the ⚙️ gear in the store app, or the **Me** tab in the student app. The choice is saved in the browser; the first visit follows the browser language (zh-TW otherwise). Shop and menu names stay in Chinese. Students identify themselves with **name + Taiwan mobile number** (not a student ID)

> ⚠️ This is an MVP with **classroom-grade accounts**: students log in with their **Taiwan mobile number** (09xxxxxxxx) + password, each shop has its own account, and admins use a separate admin app. It all runs over plain HTTP on a local network, so do not use real passwords. The store board shows the name and a masked number (e.g. 0912-***-678).
> School Google account login comes later (see TODO below).
> Shop names and locations in `seed.py` are **real NCCU-area businesses**. Menu items follow published menus where we could find them; **some prices are demo estimates**. Orders, queues and feedback are **made-up sample data** for demos, not real wait times. Queue and report orders are **not** attached to the classroom demo student (陳小美 / 0912-345-678), so a fresh seed leaves that number with 0 orders and 0 points.

---

## Project structure (backend + three frontends)

```
queueless/
├── demo.py           One command to start everything for a demo (macOS / Linux / Windows; see DEMO.md)
├── DEMO.md           4–5 minute classroom demo script (Traditional Chinese)
├── backend/          Backend: Python + FastAPI + SQLite (all data and logic live here)
│   ├── app/
│   │   ├── main.py        Entry point: creates the FastAPI app, sets up CORS, mounts routers
│   │   ├── config.py      Every tunable number (crowd thresholds, fallback item prep minutes, points, feedback calibration)
│   │   ├── database.py    SQLite database connection (+ in-place upgrades of older databases)
│   │   ├── auth.py        Accounts: PBKDF2 password hashing, bearer-token sessions, role checks
│   │   ├── demo_accounts.py  Demo logins (admin / store<id> / 陳小美), also added to old DBs on start
│   │   ├── models.py      Tables & API schemas (stores, menus, orders, order feedback, points)
│   │   ├── services.py    Business logic: pickup numbers, wait estimate, traffic light, ETA, points
│   │   ├── reports.py     Shop sales reports (day / month / year totals, items, series)
│   │   ├── recommend.py   「For you」 recommendation scoring (the formula is in the file header)
│   │   ├── preferences.py Taste questionnaire: options, saving, diet keywords, budget price-fit (rules in the file header)
│   │   └── routers/
│   │       ├── auth.py    /auth: register, login, logout, me, change password
│   │       ├── preferences.py /preferences: the student's own taste preferences (GET / PUT / DELETE)
│   │       ├── student.py Student-side API (browsing is public; ordering/points need a student login)
│   │       ├── store.py   Store-side API (counter, board, item settings, reports) — login + own shop only
│   │       └── admin.py   /admin: overview, shop management, account management — admin only
│   ├── seed.py            Sample data (34 real NCCU-area shops, incl. 2 in Dah Hsian Library; Google Maps rating snapshot, with demo menus/orders, costs and item prep times)
│   └── requirements.txt   Python dependencies
├── web-student/      Student web app: React + TypeScript + Vite (mobile first)  → port 5760
├── web-store/        Store web app: React + TypeScript + Vite (tablet/desktop)  → port 5761
│                     (#counter / #board / #calling / #reports / #costs; log in first,
│                     except the public calling screen http://localhost:5761/?store=6#calling)
└── web-admin/        Admin web app: React + TypeScript + Vite (desktop)  → port 5762
                      (#overview / #stores / #accounts; admin login only)
```

## How the parts talk to each other

```
 Student's phone        Store's tablet/computer     Admin's computer
 web-student (5760)     web-store (5761)            web-admin (5762)
        │        HTTP + JSON (fetch) + Authorization: Bearer <token>
        └────────────────────┬──────────────────────────┘
                       ▼
              backend (FastAPI, 8760)
                       │ SQLModel
                       ▼
               SQLite: queueless.db
```

- Neither frontend **touches the database directly**; they only call the backend API with `fetch()` (a URL plus JSON).
- The backend validates data, calculates wait times, saves to the database, and returns results as JSON.
- The frontends re-ask the backend every few seconds (**polling**), so the screen updates on its own.
- Because the frontends (5760/5761/5762) and the backend (8760) are on different origins, the backend configures **CORS** to allow them.

### Accounts and roles (`backend/app/auth.py`)

| Role | Logs in with | Can do |
| --- | --- | --- |
| `student` | mobile number + password (self sign-up in the student app), or an NCCU Google account (optional, see below) | Order, see own orders / points / history, confirm pickup, give feedback, personalised recommendations |
| `store` | username (e.g. `store6`) + password, bound to one shop | Everything under `/store/{its own id}/...`: counter, board, open/pause, item costs & prep times, reports |
| `admin` | username + password | `/admin/...` (overview, shops, accounts) and the store app for **any** shop (operations only: reports and item costs are hidden, and the report / cost APIs return 403, because a shop's revenue is private to that shop) |

- Passwords are stored only as **PBKDF2-SHA256 hashes with a per-account salt** (Python's built-in `hashlib`, no extra package). No plaintext.
- Logging in returns a random token; the frontends keep it in `localStorage` and send `Authorization: Bearer <token>`. The database stores only the token's SHA-256. Tokens expire after 7 days; logout, password changes, password resets and disabling an account revoke them.
- Not logged in → **401**; logged in but not allowed (another shop, not an admin, someone else's phone) → **403**; someone else's order → **404**.
- Public without login: shop list, menus, map, recommendations (cold start when logged out), and the calling screen (`GET /stores/{id}/calling` — numbers only, no personal data, so it can sit on a projector).
- A student account's login **is** its mobile number, which is also the key for orders and points, so the existing phone → orders / points / reports linkage is unchanged. Seeded history customers have no accounts (their orders still count in reports); if one of those numbers signs up later, its history carries over.
- Admins can hide a shop: hidden shops disappear from the student list, map, recommendations and categories, but keep their data and accounts.

> ⚠️ **Classroom-grade auth.** Everything runs over plain HTTP on a local network, there is no HTTPS, no rate limiting and no password recovery. Fine for a class demo; do not reuse real passwords.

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

### How are recommendations scored? (`backend/app/recommend.py`)

Everything is a number from 0 to 1, then added with weights (no model, no training):

- **wait** = `max(0, 1 − system-estimate minutes / 30)` · **dist** = `max(0, 1 − km / 1.2)` (from you, or from the NCCU main gate) · **time** = 1.0 if the shop suits this hour (morning → brunch, afternoon → drinks, late → late-night), 0.5 neutral, 0.15 if not · **taste** = `0.6 × share of your orders in this category + 0.4 × the shop sells an item you often order` · **pop** = log-scaled picked-up orders in the last 30 days (only used with no history) · **price** = how close the shop's median price is to what you usually pay.
- **No wait right now** (open shops with a green light, < 10 min): `0.45·wait + 0.20·dist + 0.15·time + 0.20·taste` (or `0.20·pop` with no history).
- **Like what you usually eat** (needs history): for each shop you often order from (up to 3) and each other open shop, `similarity = 0.4·same category + 0.4·tag overlap (Jaccard) + 0.2·sells an item you order` (at least 0.3), then `score = 0.40·similarity·how often you order there + 0.30·wait + 0.15·dist + 0.10·time`, plus **+0.25 crowd-spreading bonus** when your usual shop is ≥ 15 min and this one is at least 8 min faster (and ≤ 15 min itself). The reason reads “阿關麵店 is 28 min now; 大隻佬食堂 has 牛肉麵 too, only 8 min”.
- **Try something new** (needs history): categories you have never ordered, one shop per category, wait ≤ 15 min: `0.40·wait + 0.20·dist + 0.20·time + 0.20·price`.
- **Cold start** (no history): only **No wait right now** and **Popular picks** (`0.50·pop + 0.30·wait + 0.20·dist`, wait ≤ 15), plus a soft note that it will get better after a few orders.
- **Taste preferences (optional sign-up questionnaire, `backend/app/preferences.py`)**: after registering, a student can answer four skippable questions (favourite categories, budget per meal, walking time, dietary restrictions); they can edit them later under **Me → Taste preferences**. They change the ranking like this:
  - **Favourite categories** → *taste*. Cold start: `taste = 0.7 × (category is one you picked) + 0.3 × pop`; with history: `0.7 × order-history taste + 0.3 × category you picked`. A new row **Matches your taste** (picked categories only, wait ≤ 25 min): `0.35·wait + 0.25·dist + 0.15·time + 0.25·pop`. *Try something new* gets +0.15 for a picked category you have not ordered yet.
  - **Budget** (≤80 / 80–120 / 120–180 / 180+ NT$) → *price fit* (1 when the shop's median menu price is inside the band, falling off above it, only a small penalty for being cheaper). Every row becomes `0.85 × score + 0.15 × price fit`; a shop whose median price is within the band's upper limit gets an **Within budget** badge.
  - **Walking time** (5 / 10 / 15+ min) → the distance score reaches 0 at 0.4 / 0.8 / 1.2 km instead of always 1.2 km, and shops beyond 0.6 / 1.2 km are hidden (no cut-off for 15+; if fewer than 3 open shops would remain, the cut-off is skipped).
  - **Dietary restrictions** (no spicy / vegetarian / no beef / no seafood) → a filter. The database has no spice or vegetarian field, so it is **keyword matching on item names plus shop name / category / tags**: a shop is hidden when its name/tags hit a keyword or at least half of its menu items do (vegetarian: fewer than half veg items and no explicit 素 / 蔬 item); a shop with only some matching items stays, with its score × 0.9. It is a best-effort aid, not a guarantee. The For-you tab says how many shops were hidden.
  - Cards carry small badges (your favourite / within budget / walkable / veg options). Students without preferences are completely unaffected.
- To try it: place a few orders as 陳小美 / 0912-345-678 (e.g. 牛肉麵 at 阿關麵店), then open the **AI picks** tab. The seed does not give the demo student any history. Add `?hour=23` to the URL (e.g. `http://localhost:5760/?hour=23#foryou`) to see the late-night ranking.

### AI picks with OpenAI (optional, `backend/app/ai_recommend.py`)

The **AI picks** tab now starts with an **✨ AI picks for you** box. How it works:

1. The rule-based scorer above chooses the candidate shops (about 10 open shops; with a typed request, the top 20 open shops by rule score, **plus every shop whose name, category, tags or menu items match a keyword in the request**, including synonyms such as 拉麵 / ramen / らーめん; matching shops are flagged `matches_query`, and a matching shop that is closed is included with `is_open: false` so the reply can say it is closed). The prompt tells the model to put shops matching what the student explicitly asked for first (shortest wait among them, long waits stated honestly) and never to say a requested kind of food doesn't exist when a matching shop is open. If open matching shops exist but the model picked none of them, the server retries once and then puts the best matching shop first. The rule-based fallback uses the same keyword matching.
2. The candidates (wait minutes, distance, median price, a few menu items, your taste badges), your preferences, a summary of your order history and the time of day go to OpenAI as a small JSON, using **Structured Outputs**. The model re-ranks the top picks (short waits first, to spread the crowd) and writes a friendly one-or-two-sentence reason for each, plus a one-line summary.
3. The server **only accepts shop IDs from the candidate list**; invented or duplicate IDs are dropped.
4. The student can also type a request, e.g. 「想吃熱的、100 塊以內、不要排隊」 (80 characters max, a few chips are provided). The existing rule-based rows stay below under “More picks”.

**It never breaks the demo.** With no key, a timeout (10 s), an API error, a rate limit or an unusable answer, the backend quietly returns the rule-based picks with `ai_used: false` + a `fallback_reason`; the box then shows a grey **Rule-based** label and the normal rule reasons (a typed request is matched by simple keywords / price / “no queue” instead).

**Turn it on (on your own machine):**

```bash
cp .env.example .env      # in the project root; .env is git-ignored
# edit .env and put your key after OPENAI_API_KEY=   (https://platform.openai.com/api-keys)
python demo.py            # prints "✨ AI picks: enabled (model …)" when the key is found
```

A real environment variable (`export OPENAI_API_KEY=…`, or `$env:OPENAI_API_KEY=…` in PowerShell) works too and wins over `.env`; `backend/.env` is also read. Never commit or paste the key anywhere — it is only read by the backend and is never logged or sent to the browser.

| Setting | Default | Meaning |
|---|---|---|
| `OPENAI_API_KEY` | (empty) | Empty = rule-based picks only |
| `OPENAI_MODEL` | `gpt-6-luna` | Any chat-completions model with Structured Outputs; `gpt-4.1-mini` and `gpt-4o-mini` also work |
| `OPENAI_TIMEOUT_SECONDS` | `10` | Longer than this → fallback |
| `OPENAI_REASONING_EFFORT` | `none` | Only for reasoning models (`gpt-5*` / `gpt-6*`) |
| `QUEUELESS_AI` | (on) | `off` forces rule-based picks |

**Cost control:** results are cached for 2 minutes per student / rounded location (~100 m) / hour / candidate set / request, so the 30-second refresh of an open screen mostly hits the cache; free text is limited to 80 characters; each user may trigger at most 12 real calls a minute (60 for the whole server), after which the fallback is used. Every real call prints one line to the backend log: model, prompt / completion tokens, latency and an estimated cost (never the key). **Measured with `gpt-6-luna`** (US$0.10 / 1M input tokens, US$0.50 / 1M output): about 1,500–1,950 input + 130–160 output tokens per call for the default picks (≈ US$0.00025), and 2,500–2,750 input + 115–160 output for a typed request (≈ US$0.00033), roughly 1.5–2.5 s each. That is about **NT$0.01 per call, or NT$10 per 1,000 calls**; a screen left open costs at most about NT$0.3 per hour.

### NCCU Google sign-in (optional, `backend/app/google_auth.py`)

Students can sign in with their NCCU Google account (`@g.nccu.edu.tw`, or `@nccu.edu.tw`) instead of a password. It is **off by default**: with no `GOOGLE_CLIENT_ID` the Google button is hidden and mobile + password login works exactly as before. It uses Google Identity Services in the browser; there is no Supabase and no extra database: Google accounts live in our own SQLite `Account` table and use the same session tokens as password login.

**How it works**

1. The student app asks `GET /auth/google/config`. If a client ID is configured it loads Google's script and shows the **Sign in with Google** button on the login / sign-up page (and **Link Google** under *Me → Account*).
2. Google returns an **ID token** (a signed JWT). The browser POSTs it to `POST /auth/google`.
3. The backend sends the token to Google's `tokeninfo` endpoint, which checks the signature and expiry. We then check: `aud` = our `GOOGLE_CLIENT_ID` (a token issued to some other site is rejected), `iss` = Google, not expired, email verified, email domain is `g.nccu.edu.tw` / `nccu.edu.tw` (override with `GOOGLE_ALLOWED_DOMAINS`), and the `hd` claim, if present, is one of those too.
4. Valid → the backend finds the account by the Google `sub` (the permanent Google user id; the email may change) or creates a **student** account (`is_new: true`), then returns our normal `{token, account}`. After that, requests are identical to password login. Google users can never become store / admin accounts.

**Phone number.** Orders, points and "my orders" are keyed by mobile number, so a Google account needs one:

- A brand-new Google account has no phone yet (`account.phone = null`, internal login `google-xxxxxxxx`). The app sends it to **#phone**: "one more step, enter your mobile number" (it stays there until a number is saved; there is a log-out button). Ordering without a phone returns 409.
- Saving the phone (`POST /auth/phone`) turns it into a normal student account whose login is that number, so past orders and points on that number carry over, then the app continues to the **#onboarding** survey (skippable) like a phone sign-up.
- If that number already belongs to a phone + password account, saving is refused (409). Log in to that account with the phone + password and use **Me → Account → Link Google** (`POST /auth/google/link`); afterwards both ways open the same account. A returning Google user goes straight in and is never asked again.
- A Google-only account has no password. *Me → Account → Set a password* lets them also log in with mobile + password.
- Same caveat as phone sign-up: the number is **not verified by SMS**, so anyone could type someone else's number. Fine for a class demo.

**Set it up** (needs a Google account; about 5 minutes; **one person creates the client ID and shares it with the team**, it is not a secret):

1. Open <https://console.cloud.google.com/> → project picker → **New project** (name e.g. `queueless`).
2. **APIs & Services → OAuth consent screen** (called *Google Auth Platform* in newer consoles) → **Get started** → app name `Queueless`, your email as support email → Audience **External** → finish. Then under **Audience** press **Publish app** (so every NCCU student can sign in; the app only asks for basic email / profile, so no Google review is needed). If you leave it in *Testing*, only the test users you add there can sign in.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID** (*Google Auth Platform → Clients → Create client*) → Application type **Web application** → name `Queueless web`.
4. **Authorized JavaScript origins** → *Add URI*: `http://localhost:5760` (add `http://127.0.0.1:5760` too if you use that address). If you start the demo with `--port-base N`, add `http://localhost:N+1` (for example 9461 for `--port-base 9460`). Leave **Authorized redirect URIs** empty: the button works without one. Press **Create** and copy the **Client ID** (`1234567890-abc….apps.googleusercontent.com`). You do **not** need the client secret.
5. In the project root run `cp .env.example .env`, set `GOOGLE_CLIENT_ID=<the client ID>` in `.env` (git-ignored), and restart `python demo.py`. The terminal then shows a `🔐 Google 登入  已啟用` line (enabled); open <http://localhost:5760> → Log in → the Google button appears. Google can take a few minutes to accept a new origin.
6. Limits: Google only allows `localhost` over plain HTTP, so the Google button works on `http://localhost:5760` but **not** on a phone using `http://192.168.x.x:5760` (`--lan`); phone + password login still works there. A public deployment would need HTTPS and its own origin.

| Setting | Default | Meaning |
|---|---|---|
| `GOOGLE_CLIENT_ID` | (empty) | Empty = no Google button, `/auth/google*` returns 404 |
| `GOOGLE_ALLOWED_DOMAINS` | `g.nccu.edu.tw,nccu.edu.tw` | Allowed email domains, comma separated |

Backend tests (mocked Google, no network): `cd backend && pip install -r requirements-dev.txt && python -m pytest tests -q`.

### Opening hours (`backend/app/hours.py`, `backend/seed_hours.py`, `backend/app/clock.py`)

Every store has weekly opening hours (Asia/Taipei). **A closed store cannot be ordered from**, the student app greys out ordering, and the recommender / AI picks skip it.

- **Format** (`Store.opening_hours`, JSON text): `{"mon": [["11:00","14:00"],["17:00","20:00"]], …, "sun": []}`. Up to 4 ranges per day; `[]` = closed that day; end `"24:00"` = midnight; an end earlier than the start (`17:30`–`01:00`) runs overnight and counts toward the day it started; back-to-back ranges merge; the end time itself is already closed. A store with **no** hours data (NULL / empty) is never restricted; all seven days empty = closed all week.
- **Two different switches.** `is_open` is the manual *pause orders* switch (暫停接單). `open_now` = not paused **and** inside the hours. `closed_reason` is `"paused"`, `"hours"` or `null`. Store APIs also return `today_ranges`, `closes_at`, `next_open_at`, `opening_hours`, `hours_verified`, `hours_source`, `hours_note` and `server_now` (the student app uses the server's clock, not the phone's).
- **Who is blocked** (`services.create_order`): a **pause** blocks everything (online, store counter, admin counter). **Hours** block online orders and admin counter orders. A **store account's own counter** order is allowed outside the hours (staff may still be serving walk-ups), but not while paused. A closed store answers **409** with `detail = {code, message, message_zh, message_en, store_id, next_open_at}`; `code` is `store_closed`, `store_paused` or `pickup_after_close`. `pickup_after_close`: an online order whose estimated ready time would be later than the store's closing time is also refused (`closes_at` and `estimated_ready_at` in the detail), so nobody is promised a meal that cannot be made. Other errors are still plain strings.
- **Student app.** Cards, the store page and the map popup show 營業中 / 休息中 (open / closed) and today's hours; the store page has a weekly table with a *verified* / *estimated* badge and the source. Closed = a banner with the next open time, add-to-cart and checkout disabled. The page polls every 5 s, so a store that closes while the student is browsing locks right away; the cart stays in `sessionStorage` ("your cart is kept").
- **Store app.** New tab **營業時間 / Opening hours**: edit each day (several ranges, "copy Monday to Tue–Fri", a note), save with `PUT /store/{id}/hours` (that store's own account only; admins get 403, bad input 422; `{"opening_hours": null}` clears the hours). Edited hours are marked verified, source = 店家自行設定. The admin app only **views** the hours (Stores → hours column / dialog).
- **Data.** The seed (`backend/seed_hours.py`) has all 34 stores with a source link and a *verified* / *estimated* flag; **8 are estimated** (no reliable listing, or conflicting listings) and 大隻佬食堂's listing may be out of date (a registry entry says it stopped operating). Existing databases get the new columns automatically and `seed_updates` fills hours only where a store has none, so hours a store edited itself are never overwritten. Please check the real hours before a real launch.
- **Demo clock.** For a demo outside lunch time, run `python demo.py --fake-now "2026-12-14 12:10"` (Taipei time, a Monday lunch). The same thing works for the backend alone with `QUEUELESS_FAKE_NOW="2026-12-14 12:10"`. The fake time **keeps ticking** from that moment; add `--fake-freeze` (`QUEUELESS_FAKE_FREEZE=1`) to freeze it (tests do). `QUEUELESS_FAKE_ANCHOR` (epoch seconds) is set by `demo.py` so the seed script and the backend share one starting point; you do not set it yourself. `demo.py` prints a `🕒` line saying which clock is in use. Everything that reads the time (hours, order timestamps, "today's" numbers, the weekly leaderboard, recommendations) goes through `app/clock.py`. A badly formatted value stops the backend at startup. Without the option the real clock is used, so in the evening or on a weekend most stores show 休息中.

## Quick start (one command)

The same command works on **macOS, Linux and Windows**. It needs Python 3.10+ and Node.js 18+ (nothing else to install). Run it from the project folder:

```bash
python demo.py              # reset sample data, start backend + all three apps (Ctrl+C stops all)
python demo.py --keep-data  # keep the existing database
python demo.py --lan        # also reachable from phones on the same Wi-Fi
python demo.py --port-base 9000  # move all four ports if they clash with another project
```

If your Mac has no `python` command, use `python3 demo.py` instead. The first run installs packages automatically (internet needed), and the student page opens in your default browser. See [DEMO.md](DEMO.md) for the classroom demo script.

**Ports.** Defaults: backend **8760**, student **5760**, store **5761**, admin **5762** (chosen so they don't clash with the usual 8000 / 5173–5175). If one of them is taken, shift everything with `--port-base N`: backend = **N**, student = **N+1**, store = **N+2**, admin = **N+3** (for example `--port-base 9000` → 9000 / 9001 / 9002 / 9003). `demo.py` passes the ports to the frontends (`QUEUELESS_WEB_PORT`, `VITE_API_PORT`) and to the backend's CORS allow-list (`QUEUELESS_FRONTEND_PORTS`), so the apps still find each other. `--port-base` combines with `--lan` and `--keep-data`. If you start things by hand instead, run the backend with `uvicorn app.main:app --reload --port 8760` (plain uvicorn defaults to 8000) and give it `QUEUELESS_FRONTEND_PORTS` if the frontends use non-default ports; each frontend's dev port can be set with `QUEUELESS_WEB_PORT`, and its backend port with `VITE_API_PORT`.

Demo logins (also printed by `demo.py`):

| App | URL | Login |
| --- | --- | --- |
| Student | <http://localhost:5760> | `0912-345-678` / `demo1234` (陳小美, no orders) — or sign up |
| Store | <http://localhost:5761> | `store6` / `store123` (大隻佬食堂); any shop is `store<shop id>` / `store123` |
| Calling screen | <http://localhost:5761/?store=6#calling> | no login |
| Admin | <http://localhost:5762> | `admin` / `admin123` |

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
uvicorn app.main:app --reload --port 8760    # Start! Restarts automatically when code changes
```

Open <http://localhost:8760/docs> for the **auto-generated API docs**; every endpoint has a "Try it out" button, which is great for learning backend work.

### 2. Student app (terminal 2)

```bash
cd web-student
npm install      # once
npm run dev
```

Open <http://localhost:5760>

### 3. Store app (terminal 3)

```bash
cd web-store
npm install      # once
npm run dev
```

Open <http://localhost:5761> and log in as `store6` / `store123` (大隻佬食堂). An admin login gets a shop picker in the top-right corner instead.

### 4. Admin app (terminal 4)

```bash
cd web-admin
npm install      # once
npm run dev
```

Open <http://localhost:5762> and log in as `admin` / `admin123`.

### Try the full flow

1. Student app: open 「大隻佬食堂」 → add 牛肉麵 → tap 「登入 / 註冊」 and log in as 0912-345-678 / demo1234 (or sign up) → you come back to the menu → place the order → you get a pickup number, orders ahead and a ready time
2. Store app (logged in as `store6`) → 「🧾 櫃台點餐」: tap a few items → create order → a big number appears for the walk-in customer (the next number after yours)
3. 「📋 訂單看板」: online and counter orders are in one queue. Press 「開始製作」 → 「做好了（叫號）」 on the earlier orders; the student's "orders ahead" goes down
4. Press 「開始製作」 on the student's order → a yellow **Order accepted — preparing** toast slides down. Then press 「做好了（叫號）」 → it is replaced by a red **Your order is ready!** toast (auto-dismisses after about 6 seconds). The order page shows a yellow banner and a 「我已取餐」 button, and the number appears on 「📣 叫號螢幕」. Either the student or the store can press 「我已取餐 / 已取餐」 (whichever is first counts) → +5 points if a mobile number was given. The number then leaves the calling screen.
5. On the student's order page, choose 晚 (or 早 / 準時), pick minutes from the dropdown if needed, then 送出 → +3 points; or tap 不回報 to skip. The store sees updated accuracy stats (skipped answers are ignored). After feedback or Skip, the order leaves the home screen and appears under **Me → Orders** in **Order history**
6. Switch between 繁體中文 and English with ⚙️ in the store app, or on the student app's **Me** tab (which also has Light / Dark / System appearance)
7. Store app → 「📊 營業報表」: today's / this month's / this year's orders, revenue, cost and profit, a bar chart, a **pie chart of item share**, and CSV export. 「⚙️ 品項設定」 is next to it: unit cost, plus a **default prep time** per item and its **30-day average actual prep time** (accepted/started → done) with a 「套用平均」 button. All of this stays on the shop's own machine
8. Admin app → 「總覽」 shows today's orders, active orders, open shops, registered students and the busiest shops; 「店家管理」 adds / edits / opens / hides shops (hide 胖子炸雞 and it disappears from the student app); 「帳號管理」 filters accounts by role, creates shop accounts bound to a shop, resets passwords, disables accounts and changes roles

### Other useful commands

```bash
npm run typecheck   # TypeScript type check only
npm run build       # Production build (output in dist/)
```

### Changing the backend URL (e.g. testing on a phone)

By default the frontends call the backend port (`VITE_API_PORT`, default 8760) on the same host the page was opened from (`localhost` on your computer, or the computer's LAN IP on a phone). To override it, copy `.env.example` to `.env` in `web-student/`, `web-store/` or `web-admin/`, edit `VITE_API_BASE_URL` (full URL) or `VITE_API_PORT` (port only), and rerun `npm run dev`.

Testing on a phone (same Wi-Fi): run `python demo.py --lan` and open the URLs it prints. The backend already allows private LAN origins (192.168.x.x / 10.x.x.x / 172.16–31.x.x) on ports 5760/5761/5762 for CORS.

> Upgrading from the old version (student queue reports)? The database format changed: run `python seed.py` (or `python demo.py`) once to rebuild it.

---

## Main API

🔓 = public · 🎓 = student login · 🏪 = that shop's account or an admin · 👑 = admin only

| Method | URL | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | 🔓 Student sign-up `{phone, name, password}` (password ≥ 6) → logs in |
| POST | `/auth/login` | 🔓 `{login, password, portal}` → `{token, expires_at, account}`. `login` = mobile (students) or username; `portal` = `student` / `store` / `admin` rejects the wrong kind of account (admins may use the store app) |
| POST | `/auth/logout` | Revokes the current token |
| GET | `/auth/me` | Current account |
| GET | `/auth/google/config` | 🔓 `{enabled, client_id, allowed_domains}`; `enabled` is false when `GOOGLE_CLIENT_ID` is not set |
| POST | `/auth/google` | 🔓 NCCU Google sign-in `{credential}` (Google ID token) → `{token, expires_at, account, is_new, needs_phone}`; 401 invalid / wrong audience / expired, 403 not an NCCU email, 404 when Google sign-in is off |
| POST | `/auth/google/link` | Link your NCCU Google account to the logged-in student account `{credential}` |
| POST | `/auth/phone` | Google-only student sets the mobile number `{phone}` (409 if it already belongs to another account) |
| POST | `/auth/password` | Change password `{old_password, new_password}` (other sessions are logged out); a Google-only account with no password can leave `old_password` empty to set one |
| GET | `/stores?q=&category=&crowd=&max_wait=&sort=wait` | Store list (search, filter, sort by wait) | Each store includes `rating`, `rating_count`, `ratings_as_of` (Google Maps snapshot, null if unknown).
| GET | `/leaderboard?kind=food\|drink&limit=10` | 🔓 Home weekly board: item servings ranking for this week (since Monday 12:00 Asia/Taipei) in ready / picked-up orders, with weekly servings, orders, students and the next reset time |
| GET | `/categories` | All categories |
| GET / PUT / DELETE | `/preferences` | 🎓 Own taste preferences `{categories[], budget: under80\|80_120\|120_180\|over180, walk_minutes: 5\|10\|15, diet[]: no_spicy\|vegetarian\|no_beef\|no_seafood}`; GET returns `is_set`, PUT replaces everything (all fields optional), DELETE clears |
| GET | `/recommendations?lat=&lng=` | 🔓 For-you rows (personalised from the logged-in student's history and taste preferences; cold start when logged out) (no wait / like what you eat / try new, or popular on cold start) with a reason for each shop. `lat`/`lng` optional (default: NCCU main gate); `hour=0-23` pretends it is that hour (demo/testing) |
| POST | `/recommendations/ai` | 🔓 AI picks: body `{query?, lat?, lng?, hour?, lang?}` → `{ai_used, fallback_reason, model, summary, picks:[{store, distance_m, badges, ai_reason, reason}], cached}`. Falls back to rule-based picks (`ai_used: false`) when AI is unavailable |
| GET | `/stores/{id}` | Store details + numbers now being called |
| GET | `/stores/{id}/menu` | Menu |
| GET | `/stores/{id}/calling` | Calling screen data (preparing / ready numbers) |
| POST | `/orders` | 🎓 Student online order (name + mobile come from the account) → pickup number, orders ahead, ETA |
| GET | `/orders/{id}` | 🎓 Own order status (number, orders ahead, ETA, ready) |
| POST | `/orders/{id}/pickup` | Student confirms pickup (store can also mark it picked up on the board) |
| POST | `/orders/{id}/feedback` | After pickup: `{"delta_minutes": -2}` = 2 min earlier than estimated (once per order, +3 points). Or `{"skipped": true}` to skip (no points, ignored by calibration) |
| GET | `/customers/{phone}/points` | 🎓 Own point balance and history (keyed by mobile number; 403 for anyone else's) |
| GET | `/customers/{phone}/orders` | 🎓 Own recent orders |
| GET | `/store/{id}` | 🏪 (every `/store/...` route) Store admin view (+ estimate accuracy stats) |
| PATCH | `/store/{id}/open` | Pause / resume ordering |
| PUT | `/store/{id}/hours` | 🏪 Set weekly opening hours: `{"opening_hours": {...}, "hours_note": ""}` (`null` clears; that shop's own account only; admins 403) |
| GET | `/store/{id}/menu` | Shop-side menu including `unit_cost`, `default_prep_minutes`, and `avg_prep_minutes_30d` + `prep_sample_count` (the student `/stores/{id}/menu` never includes these; for admins `unit_cost` is always `null`) |
| PATCH | `/store/{id}/menu/{item_id}/cost` | 🏪 Set or clear an item's unit cost: `{"unit_cost": 58}` / `{"unit_cost": null}` (that shop's own account only; admins get 403) |
| PATCH | `/store/{id}/menu/{item_id}/prep` | Set or clear an item's default prep time in minutes (1–120): `{"default_prep_minutes": 4}` / `{"default_prep_minutes": null}` |
| GET | `/store/{id}/report?period=day\|month\|year&date=` | 🏪 Revenue / cost / profit report (`date` = `YYYY-MM-DD` / `YYYY-MM` / `YYYY`, default = current). Only that shop's own account; admins get 403 |
| GET | `/store/{id}/orders` | Store order board (online + counter) |
| POST | `/store/{id}/orders` | Counter order (name and mobile both optional; points accrue if a mobile number is given) |
| PATCH | `/store/{id}/orders/{order_id}/status` | Update order status (pending → preparing → ready → picked_up). Pickup can also be confirmed by the student. Points go to the phone owner either way. |
| GET | `/admin/overview` | 👑 Today's orders, active orders, open & hidden shops, registered students, top 5 shops today |
| GET / POST | `/admin/stores` | 👑 All shops (including hidden) / add a shop (`name`, `category` required; menu starts empty) |
| PATCH | `/admin/stores/{id}` | 👑 Edit name / category / tags / building / latitude / longitude / description, `is_open`, `is_hidden` |
| GET | `/admin/accounts?role=&q=` | 👑 List / search accounts |
| POST | `/admin/accounts` | 👑 Create an account `{role, login, display_name, password, store_id}` (shop accounts need a shop) |
| PATCH | `/admin/accounts/{id}` | 👑 Change role / name / bound shop / `is_active` (disabling logs it out; you can't disable or demote yourself) |
| POST | `/admin/accounts/{id}/password` | 👑 Reset a password (logs that account out everywhere) |

## Suggestions

1. ✅ **Adopted (v0.2):** Instead of asking users to report how many people are in line, ask them whether **the estimated wait was accurate**: how many minutes earlier or later than the estimate they actually got their food. Queue reports are gone. The system now takes every order (online + counter, one number sequence per shop), the traffic light comes only from that queue, and the early/late feedback calibrates ready-time estimates and shows as accuracy stats for the shop.

## TODO (later phases)

- [x] Accounts: student / store / admin logins, each store manages only its own stall, admin app
- [ ] School Google account login (@nccu.edu.tw only); HTTPS + rate limiting for real use
- [ ] Menu editing (add / rename / price) from the store or admin app
- [ ] Point redemption flow (deducting points)
- [x] Bottom tab bar + rule-based recommendations (AI picks tab)
- [x] Map (the backend already stores each stall's `latitude` / `longitude`) — student app Map tab, Leaflet + OpenFreeMap vector basemap (MapLibre GL)
- [ ] Replace polling with WebSocket or push notifications to announce ready orders
- [ ] Cancel / refund an order; mark menu items sold out from the store app

## Google Maps ratings

Store list cards, map popups and the store page show a small badge like ⭐ 4.5 (1119). The numbers are a **snapshot of Google Maps ratings taken on 2026-12-12** and stored in the seed (rating, rating_count, ratings_as_of); they are not live. Live ratings would need a Google Places API key (with billing). Shops whose rating could not be found have null and show no badge. The rule-based recommender uses the rating as a light quality signal: score × (1 + 0.05 × (rating − 4)), at most ±5%; stores without a rating are unchanged.

With --keep-data, on startup the backend adds the rating columns, inserts any sample shops from seed.py that the database doesn't have yet (same name), fills missing ratings, and creates their store accounts (backend/seed_updates.py).

- ⏲️ **Past average on the student side**: everywhere the student app shows "~X min" (list, map popup, store page, AI pick cards), a small grey line underneath reads "過去平均 約 Y 分鐘" ("Past avg ~Y min"). Y is the same **past actual average** the store dashboard shows (`actual_avg_wait_minutes`). The line is hidden when the current estimate is "no wait" (0 min) or the past average is 0 or missing. The API also returns `past_avg_wait_min`: the store's real average minutes from order placed to ready over the last 30 days, or `null` if there are fewer than 3 such orders.
- ✨ **AI reply language follows the input**: an English request gets an English summary and reasons, a Chinese request gets Chinese, and with no request the UI language is used. When the AI is unavailable and rule picks are shown, those texts use the same language (`reply_lang` in the response).
- 🕒 **Opening hours on the store page are collapsed by default**: one line "▸ 🕒 Opening hours · Open now, today …"; tap to expand the weekly table.
