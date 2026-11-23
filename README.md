# Trekking Management Application (TMA) V2

Flask + SQLite backend for managing treks, staff, and trekker bookings.

## Milestone progress

| Milestone | Status |
|-----------|--------|
| 0 — GitHub setup | Done |
| 1 — Database models & schema | Ready to commit |
| 2+ | Not started |

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

SQLite file is created at `instance/tma.db`. Tables and the Admin user are created automatically on startup.

### Default Admin (login only later — no registration)

| Field | Value |
|-------|--------|
| Email | `admin@tma.local` |
| Password | `Admin@123` |

## Models (Milestone 1)

- **User** — roles: `admin`, `staff`, `trekker`
- **StaffProfile** — 1:1 with staff users
- **Trek** — assigned staff, slots, status lifecycle
- **Booking** — user ↔ trek; unique `(user_id, trek_id)`

Suggested commit message:

```
Milestone-1 TMA-V2 Database Models and Schema
```
