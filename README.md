# Trekking Management Application (TMA) V2

Flask + SQLite backend for managing treks, staff, and trekker bookings.

## Milestone progress

| Milestone | Status |
|-----------|--------|
| 0 — GitHub setup | Done |
| 1 — Database models & schema | Done |
| 2 — Auth + RBAC (JWT + Vue CDN) | Done |
| 3 — Admin dashboard and management | Done |
| 4 — Staff dashboard and trek ops | Done |
| 5 — User dashboard and booking | Done |
| 6 — Booking history and status tracking | Done |
| 7 — Backend jobs (Celery + Redis) | Done |
| 8 — API performance and Redis cache | Done |
| 9+ | Not started |

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000/`.

SQLite file is created at `instance/tma.db`. Tables and the Admin user are created automatically on startup.

### Celery + Redis (Milestone 7)

Start Redis (WSL example):

```powershell
wsl -u root -e bash -lc "service redis-server start && redis-cli ping"
```

Or Docker: `docker run -d --name tma-redis -p 6379:6379 redis:7`

In separate terminals (venv activated):

```powershell
# Worker (solo pool is needed on Windows)
celery -A app.celery_app.celery worker -l info --pool=solo

# Beat (schedules — used from M7-2 onward)
celery -A app.celery_app.celery beat -l info

# Flask app
python run.py
```

Optional env: `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CELERY_TASK_ALWAYS_EAGER=1` (run tasks in-process without a worker), `REMINDER_DAYS_AHEAD`, `WEBHOOK_URL`.

Quick ping test (Redis + worker running):

```powershell
.\venv\Scripts\python.exe -c "from app.tasks import ping; print(ping.delay().get(timeout=10))"
```

### Default Admin (login only — no registration)

| Field | Value |
|-------|--------|
| Email | `admin@tma.local` |
| Password | `Admin@123` |

### Demo Staff (seeded)

| Field | Value |
|-------|--------|
| Email | `staff1@test.com` |
| Password | `Staff@123` |

Also seeds an assigned Open trek and a demo trekker booking (`demo.trekker@test.com` / `Trek@123`) so staff can see registered counts.

## Milestone 8 — API Performance and Redis Caching

Cache-aside JSON for frequent GET APIs. Redis **DB 1** (`CACHE_REDIS_URL`, default `redis://127.0.0.1:6379/1`). Celery stays on DB 0.

If Windows cannot reach WSL Redis on `127.0.0.1`, the cache helper retries the WSL VM IP. You can also set:

```powershell
$wslip = (wsl -e hostname -I).Trim().Split(' ')[0]
$env:CACHE_REDIS_URL = "redis://${wslip}:6379/1"
```

Response header `X-Cache`: `HIT`, `MISS`, or `BYPASS` (Redis down → API still works from SQLite).

### Cached endpoints

- User: `GET /api/user/treks`, `/treks/<id>`, `/bookings`
- Admin: `GET /api/admin/stats`, `/treks`, `/treks/<id>`, `/staff`, `/users`, `/bookings`, `/reports`
- Staff: `GET /api/staff/dashboard`

Auth still runs first. Writes (book/cancel/trek CRUD/staff ops/register/profile) delete related prefixes.

### TTL

| Group | TTL |
|-------|-----|
| Trek listings | 60s |
| Admin lists/stats, staff dashboard, user bookings | 30s |
| Admin reports list | 15s |

TTL is a safety net; writes invalidate immediately.

### Cache check (PowerShell)

```powershell
$login = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"demo.trekker@test.com","password":"Trek@123"}'
$h = @{ Authorization = "Bearer $($login.access_token)" }

$r1 = Invoke-WebRequest -Uri http://127.0.0.1:5000/api/user/treks -Headers $h
$r2 = Invoke-WebRequest -Uri http://127.0.0.1:5000/api/user/treks -Headers $h
$r1.Headers['X-Cache']   # MISS
$r2.Headers['X-Cache']   # HIT
```

Optional env: `CACHE_REDIS_URL`, `CACHE_TTL_TREKS`, `CACHE_TTL_LISTS`, `CACHE_TTL_REPORTS`.

### Manual checklist

- [ ] Redis on 6379; cache uses DB 1
- [ ] Second identical GET is HIT within TTL
- [ ] Book/cancel makes trek list MISS and shows updated slots
- [ ] Redis stopped → `X-Cache: BYPASS` and APIs still return 200
- [ ] Celery broker keys on DB 0 still work

## Milestone 7 — Backend Jobs (Celery + Redis)

Async jobs on Redis via Celery worker + Beat:

- **Daily trek reminders** (Beat 09:00 UTC): Booked bookings whose trek starts in `REMINDER_DAYS_AHEAD` days → Email / GChat / SMS log stubs + optional Webhook POST (`instance/notifications.log`)
- **Monthly admin report** (Beat 1st 08:00 UTC): HTML + PDF under `instance/reports/` (treks conducted, participants, popular treks); admin can also trigger manually
- **User CSV history export**: async `ExportJob`; poll status; download when complete; notify on completion

### Job API examples (PowerShell)

```powershell
$admin = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"admin@tma.local","password":"Admin@123"}'
$ah = @{ Authorization = "Bearer $($admin.access_token)" }

# Run reminders now
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/admin/jobs/reminders/run -Headers $ah

# Monthly report (current month) + list
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/admin/reports/monthly `
  -Headers $ah -ContentType "application/json" -Body '{"year":2026,"month":12}'
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/admin/reports -Headers $ah

# Trekker CSV export
$user = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"demo.trekker@test.com","password":"Trek@123"}'
$uh = @{ Authorization = "Bearer $($user.access_token)" }
$job = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/user/exports/history.csv -Headers $uh
Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/user/exports/$($job.id)" -Headers $uh
```

### UI checks

1. Admin Overview → Generate this month → HTML/PDF appear and download.
2. Trekker History → Export CSV → status becomes completed → Download.
3. With Redis + worker + beat running, scheduled reminders/reports enqueue automatically.

### Manual checklist

- [ ] Redis reachable at `127.0.0.1:6379` (or set `CELERY_BROKER_URL`)
- [ ] Celery worker starts (`--pool=solo` on Windows)
- [ ] Celery Beat starts with daily + monthly schedules
- [ ] Reminder task writes Email/GChat/SMS/Webhook lines to `instance/notifications.log`
- [ ] Monthly report HTML + PDF created under `instance/reports/`
- [ ] CSV export creates `ExportJob`, notifies user, download works for owner only
- [ ] `CELERY_TASK_ALWAYS_EAGER=1` runs tasks in-process for local demos without a worker

## Milestone 6 — Booking History and Status Tracking

Hardens history/completion on top of M3–M5 rules (Open-only booking, slot limits, Booked/Cancelled/Completed, staff assignment isolation, admin all-bookings).

- Staff marks trek **Completed** → remaining **Booked** participants become **Completed** (slots not restored)
- Staff cancels a **Booked** participant → `available_slots += 1`
- User History tab shows Cancelled/Completed with trek dates and assigned staff
- Admin bookings: filter by `status` and search `q` (user name/email/trek name); optional `trek_id`

### Admin booking filter examples (PowerShell)

```powershell
$login = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"admin@tma.local","password":"Admin@123"}'
$h = @{ Authorization = "Bearer $($login.access_token)" }

Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/admin/bookings?status=Completed" -Headers $h
Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/admin/bookings?q=Valley" -Headers $h
```

### UI checks

1. Trekker → History tab lists Cancelled/Completed with start/end dates.
2. Staff completes assigned trek → Booked participants flip to Completed; slots unchanged.
3. Admin Bookings tab → filter Completed; search by trek name.

### Manual checklist (M3–M6 rules)

- [ ] Book only when trek is Open and slots remain
- [ ] No overbook; unique active booking per user/trek
- [ ] Booking statuses: Booked / Cancelled / Completed
- [ ] User sees only own bookings; History shows completion detail
- [ ] Staff only assigned treks/participants (others 403)
- [ ] Trek Completed cascades Booked → Completed without restoring slots
- [ ] Staff/user cancel from Booked restores one slot
- [ ] Admin can list and filter all historical bookings (`status`, `q`)

## Milestone 5 — User Dashboard and Trek Booking

Trekkers can:

- Update profile (name, phone, password)
- Browse **Open** treks with filters (difficulty, location, min duration, search)
- Book treks (blocks Closed/full/duplicate Booked)
- View bookings/history and cancel Booked bookings (slots restored)

### User API examples (PowerShell)

```powershell
# Register + login
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/register `
  -ContentType "application/json" `
  -Body '{"name":"New Trekker","email":"newtrek@test.com","password":"Trek@123"}'
$login = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"newtrek@test.com","password":"Trek@123"}'
$h = @{ Authorization = "Bearer $($login.access_token)" }

# Open treks + filters
Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/user/treks?difficulty=Easy" -Headers $h

# Book (replace id)
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/user/treks/1/book -Headers $h

# My bookings + cancel
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/user/bookings -Headers $h
Invoke-RestMethod -Method PATCH -Uri http://127.0.0.1:5000/api/user/bookings/1/cancel -Headers $h
```

### UI checks

1. Register/login as trekker → My dashboard tabs: Available treks / My bookings / History / Profile.
2. Filter treks → Book → appears under My bookings with Cancel.
3. Cancel → slots increase; can book again if Cancelled.
4. Closed or full trek booking fails via API.

### Manual checklist

- [ ] Profile update works
- [ ] Only Open treks listed
- [ ] Book decrements slots; duplicate Booked → 409
- [ ] Closed / 0 slots → 400
- [ ] Cancel increments slots
- [ ] Staff token cannot call `/api/user/*` (403)

## Milestone 4 — Staff Dashboard and Trek Operations

Staff can only manage treks assigned to them:

- Dashboard: assigned treks + registered (Booked) count
- Update slots and status: `Open` / `Closed` / `Ongoing` / `Completed`
- View participants; set booking status Booked / Cancelled / Completed
- Unassigned trek access → 403

### Staff API examples (PowerShell)

```powershell
$login = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"staff1@test.com","password":"Staff@123"}'
$h = @{ Authorization = "Bearer $($login.access_token)" }

# Assigned treks + counts
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/staff/dashboard -Headers $h

# Update slots/status (replace trek id)
Invoke-RestMethod -Method PATCH -Uri http://127.0.0.1:5000/api/staff/treks/1 -Headers $h `
  -ContentType "application/json" `
  -Body '{"available_slots":8,"status":"Ongoing"}'

# Participants
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/staff/treks/1/participants -Headers $h
```

### UI checks

1. Login as `staff1@test.com` → Staff dashboard lists assigned treks and registered counts.
2. Manage a trek → change slots/status → Save.
3. Participants → Cancel / Complete / Booked.
4. Admin/trekker tokens cannot call `/api/staff/dashboard` (403).

### Manual checklist

- [ ] Staff login works with seeded account
- [ ] Dashboard shows only assigned treks
- [ ] Slots + status update works; `Pending` rejected
- [ ] Participants list + booking status update
- [ ] Wrong trek / unassigned → 403/404

## Milestone 3 — Admin Dashboard and Management

Admin JWT APIs + Vue Bootstrap tabs on `#admin`:

- Overview stats (treks, users, staff, bookings)
- Trek create / update / delete / search / assign staff
- Staff create + deactivate / blacklist
- Trekker list + deactivate / blacklist
- Bookings history (read-only; status/search filters in M6)

### Admin API examples (PowerShell)

```powershell
$login = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"admin@tma.local","password":"Admin@123"}'
$h = @{ Authorization = "Bearer $($login.access_token)" }

# Stats
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/admin/stats -Headers $h

# Create trek
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/admin/treks -Headers $h `
  -ContentType "application/json" `
  -Body '{"name":"Valley Trek","location":"Manali","difficulty":"Easy","duration_days":3,"available_slots":10,"status":"Open"}'

# Create staff (User + StaffProfile)
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/admin/staff -Headers $h `
  -ContentType "application/json" `
  -Body '{"name":"Guide One","email":"guide1@test.com","password":"Staff@123","contact_details":"9876543210"}'

# Assign staff to trek (replace IDs)
Invoke-RestMethod -Method PATCH -Uri http://127.0.0.1:5000/api/admin/treks/1/assign -Headers $h `
  -ContentType "application/json" `
  -Body '{"assigned_staff_id":2}'
```

### UI checks

1. Login as admin → Admin dashboard with Overview / Treks / Staff / Users / Bookings tabs.
2. Create a trek and a staff member; assign staff from the trek form.
3. Search treks/staff/users; blacklist a trekker → that login returns 403.
4. Trek with `Booked` bookings cannot be deleted (API returns 400).

### Manual checklist

- [ ] Stats show live totals
- [ ] Trek CRUD + search works
- [ ] Staff create + login as that staff works
- [ ] Assign staff to trek
- [ ] Users search + blacklist/deactivate
- [ ] Bookings table lists user and trek names
- [ ] Non-admin token gets 403 on `/api/admin/*`

## Milestone 2 — Auth and RBAC

- **JWT** via Flask-JWT-Extended after login
- **Trekker** can register + login
- **Admin / staff** login only (admin is seeded; staff created by Admin in Milestone 3)
- Vue CDN + Bootstrap UI: login, register, role dashboards

### API quick tests (PowerShell)

```powershell
# Register trekker
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/register `
  -ContentType "application/json" `
  -Body '{"name":"Test Trekker","email":"trekker1@test.com","password":"Trek@123"}'

# Login (admin or trekker)
$login = Invoke-RestMethod -Method POST -Uri http://127.0.0.1:5000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email":"admin@tma.local","password":"Admin@123"}'
$token = $login.access_token

# Who am I?
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/auth/me `
  -Headers @{ Authorization = "Bearer $token" }
```

## Models (Milestone 1)

- **User** — roles: `admin`, `staff`, `trekker`
- **StaffProfile** — 1:1 with staff users
- **Trek** — assigned staff, slots, status lifecycle
- **Booking** — user ↔ trek; unique `(user_id, trek_id)`
