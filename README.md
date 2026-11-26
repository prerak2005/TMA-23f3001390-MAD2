# Trekking Management Application (TMA) V2

Flask + SQLite backend for managing treks, staff, and trekker bookings.

## Milestone progress

| Milestone | Status |
|-----------|--------|
| 0 — GitHub setup | Done |
| 1 — Database models & schema | Done |
| 2 — Auth + RBAC (JWT + Vue CDN) | Done |
| 3+ | Not started |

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

## Milestone 2 — Auth and RBAC

- **JWT** via Flask-JWT-Extended after login
- **Trekker** can register + login
- **Admin / staff** login only (admin is seeded; create staff in DB until Admin milestone)
- Vue CDN + Bootstrap UI: login, register, role dashboard shells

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

# Role ping (admin OK, trekker should get 403)
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/admin/ping `
  -Headers @{ Authorization = "Bearer $token" }
```

### UI checks

1. Register a trekker → lands on **My dashboard**; token in Local Storage (`tma_token`).
2. Login as admin → **Admin dashboard** shows name/email from `/api/auth/me`.
3. Paste `#admin` while logged in as trekker → redirected to `#user`.
4. Logout → token cleared; dashboards bounce to login.

### Create a demo staff user (until Admin milestone)

```powershell
python -c "from app import create_app, db; from app.models import User; app=create_app(); app.app_context().push(); u=User(name='Staff One', email='staff1@test.com', role='staff'); u.set_password('Staff@123'); db.session.add(u); db.session.commit(); print('ok')"
```

Then login with `staff1@test.com` / `Staff@123`.

### Manual checklist

- [ ] App starts; admin exists (`admin@tma.local` / `Admin@123`)
- [ ] Trekker register works (API + UI)
- [ ] Duplicate email rejected
- [ ] Admin login works; no admin register
- [ ] Trekker → trekker dashboard; Admin → admin dashboard
- [ ] Staff login works for an existing staff user
- [ ] `/api/auth/me` without token → 401
- [ ] Wrong-role ping (trekker → `/api/admin/ping`) → 403
- [ ] Logout clears token

Suggested commit message:

```
Milestone-2 TMA-V2 Auth and RBAC
```

## Models (Milestone 1)

- **User** — roles: `admin`, `staff`, `trekker`
- **StaffProfile** — 1:1 with staff users
- **Trek** — assigned staff, slots, status lifecycle
- **Booking** — user ↔ trek; unique `(user_id, trek_id)`
