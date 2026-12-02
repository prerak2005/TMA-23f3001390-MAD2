# Trekking Management Application (TMA) V2

Flask + SQLite backend for managing treks, staff, and trekker bookings.

## Milestone progress

| Milestone | Status |
|-----------|--------|
| 0 — GitHub setup | Done |
| 1 — Database models & schema | Done |
| 2 — Auth + RBAC (JWT + Vue CDN) | Done |
| 3 — Admin dashboard and management | Done |
| 4+ | Not started |

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000/`.

SQLite file is created at `instance/tma.db`. Tables and the Admin user are created automatically on startup.

### Default Admin (login only — no registration)

| Field | Value |
|-------|--------|
| Email | `admin@tma.local` |
| Password | `Admin@123` |

## Milestone 3 — Admin Dashboard and Management

Admin JWT APIs + Vue Bootstrap tabs on `#admin`:

- Overview stats (treks, users, staff, bookings)
- Trek create / update / delete / search / assign staff
- Staff create + deactivate / blacklist
- Trekker list + deactivate / blacklist
- Bookings history (read-only)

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
