# Style notes (TMA UI theme)

**One-sentence summary:** all colours, the font, corner radius and shadow are CSS variables at the top of `frontend/static/css/custom.css`, and Bootstrap's own variables are pointed at them, so every Bootstrap component picks up the forest-green / sand / orange trekking theme without custom components.

## Palette

| Variable | Hex | Used for |
|----------|-----|----------|
| `--tma-primary` | `#2f5d46` | Forest green: navbar, main buttons, links, `success` |
| `--tma-primary-dark` | `#234736` | Hover/pressed green, Bootstrap `primary` |
| `--tma-bg` | `#f5efe4` | Warm sand page background |
| `--tma-surface` | `#ffffff` | Cards, tables, forms |
| `--tma-text` | `#2b2b2b` | Dark charcoal text |
| `--tma-muted` | `#6b6458` | Secondary text |
| `--tma-accent` | `#d98a3d` | Muted orange: `warning` buttons/badges (e.g. Pending) |
| `--tma-danger` | `#b5483b` | Brick red: delete / cancel |
| `--tma-secondary` | `#7a7468` | Neutral grey-brown: `secondary` |
| `--tma-info` | `#4f7f8a` | Muted teal: `info` (e.g. Refunded) |
| `--tma-border` | `#e3d9c6` | Soft sand borders |

Bootstrap mapping: `--bs-primary/-success/-warning/-danger/-secondary/-info` **and their `-rgb` versions** (needed by `text-bg-*` badges), `--bs-body-color`, `--bs-link-color(-rgb)`, alert `*-bg-subtle / *-border-subtle / *-text-emphasis`. Buttons are set explicitly through `--bs-btn-*` variables because Bootstrap 5.3 buttons read those.

Badge text: Bootstrap hard-codes black text on `text-bg-info` / `text-bg-warning` with `!important`, so `custom.css` overrides those two with `!important` too (white on teal, charcoal on orange). These are the only `!important` rules on badges.

`--bs-body-bg` stays **white**: Bootstrap uses it to paint inputs, tables and modals. The sand colour is applied only to `<body>`.

## Font, shape, depth

- Font: **Nunito** (Google Fonts, weights 400/600/700) → `--tma-font`
- Radius: `--tma-radius` 0.75rem (cards), `--tma-radius-sm` 0.5rem (buttons, inputs, badges)
- Shadow: `--tma-shadow` `0 2px 10px rgba(43,43,43,0.08)` (navbar, cards)

## CDN extras

- Bootstrap Icons 1.11.3 (`<i class="bi bi-...">`)
- Google Font Nunito
- Chart.js (only on landing + admin analytics). Chart colours are the same hex values as the palette, kept in `CHART_COLORS` / `DIFFICULTY_COLORS` at the top of `app.js`, because Chart.js draws on a canvas and cannot read CSS variables:
  - Bookings / New bookings / Booked → forest green `#2f5d46`
  - Completed / participants → teal `#4f7f8a`
  - Cancelled → grey-brown `#7a7468` (same as the Cancelled badge)
  - Difficulty doughnut → Easy green, Moderate orange, Hard red (same as the difficulty badges)

## Bootstrap components / classes used

- **Navbar:** `navbar navbar-expand-md navbar-dark`, `navbar-brand`, `navbar-toggler`, `collapse navbar-collapse`, `btn-outline-light`, `badge`, `align-self-start align-self-md-center` (role badge keeps its size in the mobile menu)
- **Landing page:** hero `section` + `btn-warning btn-lg` (accent CTA), `spinner-border` while loading, stat cards (`card` + `d-flex align-items-center gap-3`), chart cards with `card-header`, trek card grid `col-12 col-md-6 col-lg-4` with `card-footer`, `list-unstyled` for trek details
- **Trekker dashboard:** stat cards (`col-12 col-sm-4`), `nav nav-tabs` with icons, filter row inside a `card` (`row g-2 align-items-end`, `form-select`, `input-group`), trek card grid `col-12 col-md-6 col-lg-4` with `card-footer` (slots + Book), `table table-hover align-middle` inside `card overflow-hidden` (rounded corners), `table-responsive`, `btn-warning` for Pay now, `btn-outline-danger` for Cancel, `spinner-border-sm` inside busy buttons, `modal-dialog-centered` pay modal, profile form in `card` + `card-header`
- **Staff dashboard:** stat cards (assigned / open now / completed, counted with `staffTreks.filter(...)` in the template), treks table inside `card overflow-hidden` with a `card-header` + Refresh button, `table-hover`, difficulty + status badges, `btn-outline-primary` Manage; manage view: `btn-outline-secondary` Back, update form `card` (`col-12 col-lg-4`), participants `card` (`col-12 col-lg-8`) with count `badge-soft`; action buttons Complete = `btn-success`, Booked = `btn-outline-secondary`, Cancel = `btn-outline-danger`; `empty-state` for no treks / no participants
- **Admin dashboard:** tabs with icons; Overview stat cards + "Treks by status" badges (`fs-6`) + reports `list-group list-group-flush` with Download buttons; Analytics payment stat cards + 4 chart cards with `card-header`; Treks/Staff forms in a `card` with `card-header` and a two-column `row g-2` for short fields; lists in `card overflow-hidden` with a search `input-group` in a `card-body border-bottom`, `table-hover`; Edit = `btn-outline-primary`, Delete/Blacklist = `btn-outline-danger`, Deactivate = `btn-outline-secondary`; Bookings filter row like the trekker filters; `empty-state` for every empty list; small inline `spinner-border-sm` while `adminLoading`
- **Login / Register:** `card`, `row justify-content-center`, `col-12 col-md-6 col-lg-4`, `form-label`, `form-control`, `input-group` + `input-group-text`, `form-text`, `btn btn-success w-100`, `spinner-border spinner-border-sm`, `alert alert-danger / alert-success`

## Custom classes (all in custom.css)

| Class | Purpose |
|-------|---------|
| `.tma-navbar` | Forest-green navbar background + shadow |
| `.tma-role-badge` | Translucent white badge showing the user's role |
| `.auth-card` | Extra padding inside the login/register card |
| `.auth-icon` | Large green icon at the top of login/register |
| `.stat-icon` / `.stat-icon-accent` | Round tinted icon on a stat card (green / orange) |
| `.stat-number` | Big bold number on a stat card |
| `.empty-state` | Centred friendly message + large faded icon when a list is empty |
| `.badge-easy` / `.badge-moderate` / `.badge-hard` | Difficulty badges: green / orange / red. Template picks one with `'badge-' + t.difficulty.toLowerCase()` |
| `.badge-soft` | Light-green badge (the "Approved" trek status from `statusBadgeClass`) |
| `.tma-hero` | Green gradient banner on the landing page |
| `.tma-chart` | Fixed-height box so Chart.js resizes inside cards |
| `.nav-tabs-scroll` | Tabs scroll sideways on small screens (`overflow-y: hidden` stops a stray vertical scroll arrow) |
| `.tma-toast-wrap` | Keeps toasts above other content |

## Progress

- [x] Step 1: theme variables, navbar, login, register
- [x] Step 2: landing page
- [x] Step 3: trekker dashboard
- [x] Step 4: staff dashboard
- [x] Step 5: admin dashboard

## Notes

- Tables: `custom.css` gives every `.table` the same cell padding, a sand header row with small uppercase labels, and a light-green hover colour (`--bs-table-hover-bg`).
- Dates in booking tables use `(b.booking_date || '').slice(0, 10)` in the template to show only `YYYY-MM-DD`.
- Profile phone/password fields have `autocomplete="tel"` / `autocomplete="new-password"` so Chrome does not autofill the login email/password into them.
