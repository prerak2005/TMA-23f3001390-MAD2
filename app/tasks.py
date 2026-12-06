from datetime import date, timedelta

from app.celery_app import celery


@celery.task(name="app.tasks.ping")
def ping():
    return {"ok": True, "message": "celery worker is up"}


@celery.task(name="app.tasks.send_daily_trek_reminders")
def send_daily_trek_reminders():
    from flask import current_app

    from app.models import Booking, Trek
    from app.notifier import notify_all_channels

    days_ahead = int(current_app.config.get("REMINDER_DAYS_AHEAD", 1))
    target = date.today() + timedelta(days=days_ahead)

    rows = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .filter(Booking.status == "Booked", Trek.start_date == target)
        .all()
    )

    sent = 0
    for booking in rows:
        user = booking.user
        trek = booking.trek
        if not user or not trek:
            continue
        subject = f"Reminder: {trek.name} starts on {trek.start_date}"
        message = (
            f"Hi {user.name}, your trek '{trek.name}' at {trek.location} "
            f"starts on {trek.start_date}. Difficulty: {trek.difficulty}."
        )
        notify_all_channels(
            recipient=user.email,
            subject=subject,
            message=message,
            phone=user.phone,
            extra={"trek_id": trek.id, "booking_id": booking.id},
        )
        sent += 1

    return {"ok": True, "target_date": target.isoformat(), "reminders_sent": sent}
