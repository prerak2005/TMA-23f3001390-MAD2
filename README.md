# Trekking Management Application (TMA) V2

A web app for running trekking trips: admins set up treks and staff, guides manage assigned groups, and trekkers browse open treks, book seats, and track their history.

The backend is Flask + SQLite with JWT auth. The frontend is a single-page Vue 3 app (CDN) with Bootstrap 5 (trail/forest theme), responsive layout, booking toasts, Chart.js analytics, a public landing dashboard, and Add to Home Screen (PWA).

## Tech stack

- **Backend:** Flask, Flask-SQLAlchemy, Flask-JWT-Extended
- **Frontend:** Vue 3 (CDN), Bootstrap 5 CSS + JS, Chart.js 4 (CDN), light `theme.css`
- **Database:** SQLite (`instance/tma.db`)
- **Jobs & cache:** Celery + Redis (background reminders/reports/exports, and API response caching)
- **Tests:** pytest (`.\scripts\check.ps1` or `python -m pytest`)

## Requirements

- Python 3
- Redis (for background jobs and API caching)

On Windows:

- Start Celery workers with `--pool=solo`
- Redis via WSL or Docker is fine
- If Windows cannot reach Redis on `127.0.0.1`, set `CELERY_BROKER_URL` / `CACHE_REDIS_URL` to the WSL IP (the cache helper also tries this automatically)

## Start the app

### 1. Install dependencies

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Start Redis

WSL:

```powershell
wsl -u root -e bash -lc "service redis-server start && redis-cli ping"
```

Docker:

```powershell
docker run -d --name tma-redis -p 6379:6379 redis:7
```

### 3. Start Celery (optional but recommended)

In separate terminals with the venv activated:

```powershell
celery -A app.celery_app.celery worker -l info --pool=solo
celery -A app.celery_app.celery beat -l info
```

Worker + Beat are needed for scheduled trek reminders, monthly reports, and async CSV export.

Without Redis/worker, the web UI still runs. For jobs without a worker, you can set `CELERY_TASK_ALWAYS_EAGER=1` so tasks run in-process.

### 4. Run Flask

```powershell
python run.py
```

Open [http://127.0.0.1:5000/](http://127.0.0.1:5000/).

On first start the app creates `instance/tma.db` and seeds the demo accounts below.

### 5. Run checks (optional)

```powershell
.\scripts\check.ps1
```

This runs pytest (auth, booking, export identity, role checks).

## Demo accounts

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@tma.local` | `Admin@123` |
| Staff | `staff1@test.com` | `Staff@123` |
| Trekker | `demo.trekker@test.com` | `Trek@123` |
| Dummy staff (15) | `dummy_staff_1@tma.local` … `dummy_staff_15@tma.local` | `Dummy@123` |
| Dummy trekkers (80) | `dummy_person_1@tma.local` … `dummy_person_80@tma.local` | `Dummy@123` |

### Dummy data

On startup the app also seeds demo volume (`app/seed_dummy.py`): 15 dummy staff, 80 dummy trekkers, 20 Himalayan treks (past Completed, one Ongoing, upcoming Open/Closed/Pending) assigned round-robin to the dummy staff, and ~180 bookings spread over the last 12 months with Booked/Cancelled/Completed and Paid/Pending/Refunded payments, so dashboards and charts have data. It uses a fixed random seed (same data everywhere), runs only once (later startups skip it), and never touches existing rows. Set `SEED_DUMMY_DATA=0` to turn it off.

New trekkers can also register from the Register page. Admin and staff accounts are login-only (staff are created by an admin).

## Using the app

### Public landing page (no login)

Opening the app while logged out shows a read-only dashboard: total/open treks, trekker count, completed participations, most popular treks, monthly participation, treks by difficulty, and upcoming Open treks with their fee. It shows aggregates only — no names, emails, or phone numbers.

### Trekker

1. Register or log in.
2. **Available treks** — browse Open treks; filter by difficulty, location, duration, or search; book a seat when slots remain.
3. **My bookings** — see active Booked trips with fee and payment status; **Pay now** (simulated); cancel to free a slot.
4. **History** — Cancelled and Completed trips with dates and assigned staff; **Export CSV** for a downloadable history file.
5. **Profile** — update name, phone, or password.

### Staff

1. Log in as staff.
2. See only treks assigned to you, with how many people are Booked.
3. Open a trek to change available slots or status (`Open` / `Closed` / `Ongoing` / `Completed`).
4. Manage participants: mark Booked, Cancelled, or Completed.

### Admin

1. Log in as admin.
2. **Overview** — totals for treks, users, staff, and bookings; generate/download the monthly activity report (HTML/PDF).
3. **Analytics** — Chart.js charts: most popular treks, participation by trek (Booked/Completed/Cancelled), booking trends over 12 months, monthly participation; payment summary with simulated revenue.
4. **Treks** — create, edit, delete, search; assign staff; set dates, slots, and status.
5. **Staff** — create guides; deactivate or blacklist.
6. **Users** — search trekkers; deactivate or blacklist.
7. **Bookings** — full booking history with status filter and search (user name/email/trek name).

## How booking works

- Trekkers can book only **Open** treks with available slots.
- One booking record per user per trek; a Cancelled booking can be reopened by booking again.
- Statuses: **Booked**, **Cancelled**, **Completed**.
- Cancelling a Booked seat restores one slot.
- When staff mark a trek **Completed**, remaining Booked participants become Completed (slots are not restored).
- Staff can only manage treks assigned to them; others return 403.

## Payment simulation

Optional and fake — no gateway, no real money.

- Fee = `duration_days × TREK_FEE_PER_DAY` (default ₹1,500/day); nothing is stored on the trek.
- New bookings start with payment **Pending**. **Pay now** opens a demo card form; confirming marks the booking **Paid** and returns a `SIM-…` transaction reference.
- Cancelling a Paid booking (by the trekker or staff) marks it **Refunded**; rebooking resets it to Pending.

## Background jobs

Requires Redis + Celery worker (and Beat for schedules).

| Job | What it does | Output |
|-----|----------------|--------|
| Daily trek reminders | Notifies trekkers whose trek starts soon (Email / GChat / SMS stubs + optional webhook) | `instance/notifications.log` |
| Monthly activity report | Treks conducted, participants, popular treks | `instance/reports/` (HTML + PDF); also from Admin Overview |
| CSV history export | Async export of a trekker’s bookings | `instance/exports/`; notify when ready; download from History |

Admin can also trigger reminders and monthly reports from the API/UI when the worker is running.

## Caching

Frequent list/detail GET APIs use **cache-aside** in Redis **DB 1** (Celery uses DB 0): a HIT returns before hitting SQLite.

- Response header `X-Cache`: `HIT`, `MISS`, or `BYPASS`
- If Redis is down, the API still serves from SQLite (`BYPASS`)
- Writes (book, cancel, trek edits, etc.) clear related cache keys

Default TTLs: trek lists ~60s, dashboard lists ~30s, report list ~15s.

## UI / PWA notes

- Responsive Bootstrap nav (collapses on small screens)
- Frontend + backend validation (email format, password ≥ 6, trek date order)
- Booking confirm/cancel uses Bootstrap toasts
- Installable via browser **Add to Home Screen** (`manifest.webmanifest` + service worker)

## Project layout

```
run.py                 App entry point
config.py              Settings and env defaults
app/                   Flask blueprints, models, Celery tasks, cache helper
frontend/              Vue SPA (templates + static css/js/icons/PWA)
tests/                 pytest suite
scripts/check.ps1      Run pytest
instance/              SQLite DB, reports, exports, notification log
requirements.txt       Python dependencies
```

## Main API routes

| Area | Examples |
|------|----------|
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| User | `GET/POST /api/user/treks…`, `GET /api/user/bookings`, cancel, profile, CSV export |
| Staff | `GET /api/staff/dashboard`, trek update, participants |
| Admin | stats, `GET /api/admin/analytics`, treks CRUD/assign, staff, users, bookings, reports |
| Payment | `POST /api/user/bookings/<id>/pay` (simulated) |
| Public | `GET /api/public/stats` (no auth, aggregates only) |

All role APIs (everything except `/api/public/*`) expect `Authorization: Bearer <token>` after login.

## Environment variables

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` / `JWT_SECRET_KEY` | App and JWT secrets |
| `CELERY_BROKER_URL` | Redis broker (default `redis://127.0.0.1:6379/0`) |
| `CELERY_RESULT_BACKEND` | Celery results (default same as broker) |
| `CELERY_TASK_ALWAYS_EAGER` | `1` = run tasks in-process (no worker) |
| `REMINDER_DAYS_AHEAD` | Days before trek start for reminders (default `1`) |
| `WEBHOOK_URL` | Optional HTTP webhook for notifications |
| `CACHE_REDIS_URL` | API cache Redis (default `redis://127.0.0.1:6379/1`) |
| `CACHE_TTL_TREKS` / `CACHE_TTL_LISTS` / `CACHE_TTL_REPORTS` / `CACHE_TTL_PUBLIC` | Cache TTLs in seconds |
| `TREK_FEE_PER_DAY` | Simulated trek fee per day in INR (default `1500`) |
| `SEED_DUMMY_DATA` | `1` (default) seeds dummy staff/trekkers/treks/bookings on startup; `0` skips it |
