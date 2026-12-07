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


def _reports_dir():
    import os

    from flask import current_app

    base = os.path.abspath(os.path.join(current_app.root_path, "..", "instance", "reports"))
    os.makedirs(base, exist_ok=True)
    return base


def _build_monthly_stats(year, month):
    from calendar import monthrange

    from sqlalchemy import func

    from app.models import Booking, Trek

    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])

    completed_treks = Trek.query.filter(
        Trek.status == "Completed",
        Trek.end_date.isnot(None),
        Trek.end_date >= start,
        Trek.end_date <= end,
    ).count()

    # Fallback: if end_date missing, count by start_date in range
    if completed_treks == 0:
        completed_treks = Trek.query.filter(
            Trek.status == "Completed",
            Trek.start_date.isnot(None),
            Trek.start_date >= start,
            Trek.start_date <= end,
        ).count()

    participants = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .filter(
            Booking.status == "Completed",
            Trek.start_date.isnot(None),
            Trek.start_date >= start,
            Trek.start_date <= end,
        )
        .count()
    )

    popular_rows = (
        Booking.query.join(Trek, Booking.trek_id == Trek.id)
        .with_entities(Trek.name, func.count(Booking.id))
        .filter(
            Booking.status.in_(("Booked", "Completed")),
            Trek.start_date.isnot(None),
            Trek.start_date >= start,
            Trek.start_date <= end,
        )
        .group_by(Trek.name)
        .order_by(func.count(Booking.id).desc())
        .limit(5)
        .all()
    )
    popular_treks = [{"name": name, "bookings": count} for name, count in popular_rows]

    return {
        "year": year,
        "month": month,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "treks_conducted": completed_treks,
        "participants": participants,
        "popular_treks": popular_treks,
    }


def _write_report_html(stats, html_path):
    rows = "".join(
        f"<li>{item['name']}: {item['bookings']} bookings</li>"
        for item in stats["popular_treks"]
    ) or "<li>None</li>"
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Monthly Trekking Report</title></head>
<body>
<h1>Monthly Trekking Activity Report</h1>
<p>Period: {stats['period_start']} to {stats['period_end']}</p>
<ul>
  <li>Treks conducted (Completed): {stats['treks_conducted']}</li>
  <li>Participants (Completed bookings): {stats['participants']}</li>
</ul>
<h2>Popular treks</h2>
<ul>{rows}</ul>
</body></html>
"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)


def _write_report_pdf(stats, pdf_path):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "Monthly Trekking Activity Report")
    y -= 30
    c.setFont("Helvetica", 12)
    c.drawString(50, y, f"Period: {stats['period_start']} to {stats['period_end']}")
    y -= 24
    c.drawString(50, y, f"Treks conducted (Completed): {stats['treks_conducted']}")
    y -= 18
    c.drawString(50, y, f"Participants (Completed bookings): {stats['participants']}")
    y -= 28
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Popular treks")
    y -= 18
    c.setFont("Helvetica", 12)
    if not stats["popular_treks"]:
        c.drawString(60, y, "None")
    else:
        for item in stats["popular_treks"]:
            c.drawString(60, y, f"{item['name']}: {item['bookings']} bookings")
            y -= 16
            if y < 50:
                c.showPage()
                y = height - 50
    c.save()


@celery.task(name="app.tasks.generate_monthly_admin_report")
def generate_monthly_admin_report(year=None, month=None):
    import os

    from flask import current_app

    from app.notifier import notify_all_channels

    today = date.today()
    if year is None or month is None:
        # Previous calendar month
        first_this = today.replace(day=1)
        last_month_end = first_this - timedelta(days=1)
        year = last_month_end.year
        month = last_month_end.month

    stats = _build_monthly_stats(year, month)
    stamp = f"{year:04d}-{month:02d}"
    reports_dir = _reports_dir()
    html_path = os.path.join(reports_dir, f"monthly-report-{stamp}.html")
    pdf_path = os.path.join(reports_dir, f"monthly-report-{stamp}.pdf")
    _write_report_html(stats, html_path)
    _write_report_pdf(stats, pdf_path)

    admin_email = current_app.config.get("ADMIN_EMAIL", "admin@tma.local")
    notify_all_channels(
        recipient=admin_email,
        subject=f"Monthly trekking report {stamp}",
        message=(
            f"Report ready for {stamp}. Treks conducted: {stats['treks_conducted']}, "
            f"participants: {stats['participants']}."
        ),
        extra={"html": html_path, "pdf": pdf_path},
    )

    from app.cache import invalidate_prefixes

    invalidate_prefixes("admin:reports")

    return {
        "ok": True,
        "stats": stats,
        "html_path": html_path,
        "pdf_path": pdf_path,
        "html_name": os.path.basename(html_path),
        "pdf_name": os.path.basename(pdf_path),
    }


def _exports_dir():
    import os

    from flask import current_app

    base = os.path.abspath(os.path.join(current_app.root_path, "..", "instance", "exports"))
    os.makedirs(base, exist_ok=True)
    return base


@celery.task(name="app.tasks.export_user_history_csv")
def export_user_history_csv(job_id):
    import csv
    import os
    from datetime import datetime, timezone

    from app import db
    from app.models import Booking, ExportJob
    from app.notifier import notify_all_channels

    job = ExportJob.query.get(job_id)
    if not job:
        return {"ok": False, "error": "job not found"}

    job.status = "running"
    db.session.commit()

    try:
        bookings = (
            Booking.query.filter_by(user_id=job.user_id)
            .order_by(Booking.id.desc())
            .all()
        )
        path = os.path.join(_exports_dir(), f"history-user{job.user_id}-job{job.id}.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "trek_name",
                    "location",
                    "start_date",
                    "end_date",
                    "booking_status",
                    "trek_status",
                    "booking_date",
                    "assigned_staff",
                ]
            )
            for b in bookings:
                trek = b.trek
                staff = trek.assigned_staff if trek else None
                writer.writerow(
                    [
                        trek.name if trek else "",
                        trek.location if trek else "",
                        trek.start_date.isoformat() if trek and trek.start_date else "",
                        trek.end_date.isoformat() if trek and trek.end_date else "",
                        b.status,
                        trek.status if trek else "",
                        b.booking_date.isoformat() if b.booking_date else "",
                        staff.name if staff else "",
                    ]
                )

        job.file_path = path
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        job.error_message = None
        db.session.commit()

        user = job.user
        if user:
            notify_all_channels(
                recipient=user.email,
                subject="Your trekking history CSV is ready",
                message=f"Export job #{job.id} completed. Download it from your History tab.",
                phone=user.phone,
                extra={"job_id": job.id, "file_path": path},
            )

        return {"ok": True, "job_id": job.id, "file_path": path, "rows": len(bookings)}
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.session.commit()
        return {"ok": False, "job_id": job.id, "error": str(exc)}

