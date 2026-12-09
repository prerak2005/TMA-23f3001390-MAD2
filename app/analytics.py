from datetime import date

from flask import current_app
from sqlalchemy import func

from app.models import Booking, Trek


def trek_fee(trek):
    return trek.duration_days * current_app.config.get("TREK_FEE_PER_DAY", 1500)


def last_months(count):
    """Return ["YYYY-MM", ...] for the last `count` months, oldest first."""
    today = date.today()
    year, month = today.year, today.month
    keys = []
    for _ in range(count):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(keys))


def popular_treks(limit=5):
    rows = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .with_entities(Trek.name, func.count(Booking.id))
        .filter(Booking.status.in_(("Booked", "Completed")))
        .group_by(Trek.id, Trek.name)
        .order_by(func.count(Booking.id).desc())
        .limit(limit)
        .all()
    )
    return [{"name": name, "bookings": count} for name, count in rows]


def participation_by_trek():
    rows = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .with_entities(Trek.id, Trek.name, Booking.status, func.count(Booking.id))
        .group_by(Trek.id, Trek.name, Booking.status)
        .all()
    )
    by_trek = {}
    for trek_id, name, status, count in rows:
        item = by_trek.setdefault(
            trek_id, {"name": name, "Booked": 0, "Cancelled": 0, "Completed": 0}
        )
        item[status] = count
    return sorted(
        by_trek.values(),
        key=lambda t: t["Booked"] + t["Completed"],
        reverse=True,
    )


def booking_trends(months=12):
    month_col = func.strftime("%Y-%m", Booking.booking_date)
    rows = (
        Booking.query.with_entities(month_col, Booking.status, func.count(Booking.id))
        .group_by(month_col, Booking.status)
        .all()
    )
    keys = last_months(months)
    booked = {k: 0 for k in keys}
    cancelled = {k: 0 for k in keys}
    for month, status, count in rows:
        if month not in booked:
            continue
        booked[month] += count
        if status == "Cancelled":
            cancelled[month] += count
    return {
        "labels": keys,
        "bookings": [booked[k] for k in keys],
        "cancellations": [cancelled[k] for k in keys],
    }


def monthly_participation(months=12):
    month_col = func.strftime("%Y-%m", Trek.start_date)
    rows = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .with_entities(month_col, func.count(Booking.id))
        .filter(Booking.status == "Completed", Trek.start_date.isnot(None))
        .group_by(month_col)
        .all()
    )
    keys = last_months(months)
    counts = {k: 0 for k in keys}
    for month, count in rows:
        if month in counts:
            counts[month] = count
    return {"labels": keys, "participants": [counts[k] for k in keys]}


def difficulty_breakdown():
    rows = (
        Trek.query.with_entities(Trek.difficulty, func.count(Trek.id))
        .group_by(Trek.difficulty)
        .all()
    )
    return {difficulty: count for difficulty, count in rows}


def payment_summary():
    rows = (
        Booking.query.with_entities(Booking.payment_status, func.count(Booking.id))
        .group_by(Booking.payment_status)
        .all()
    )
    counts = {status: count for status, count in rows}
    paid_days = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .with_entities(func.sum(Trek.duration_days))
        .filter(Booking.payment_status == "Paid")
        .scalar()
        or 0
    )
    return {
        "paid": counts.get("Paid", 0),
        "pending": counts.get("Pending", 0),
        "refunded": counts.get("Refunded", 0),
        "revenue": paid_days * current_app.config.get("TREK_FEE_PER_DAY", 1500),
    }
