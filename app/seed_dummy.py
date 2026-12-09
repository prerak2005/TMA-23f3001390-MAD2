import random
from datetime import date, datetime, time, timedelta, timezone

from werkzeug.security import generate_password_hash

from app import db
from app.models import Booking, StaffProfile, Trek, User

DUMMY_USERS = 80
DUMMY_STAFF = 15
DUMMY_PASSWORD = "Dummy@123"
DOMAIN = "tma.local"
TREK_NOTE = "Seeded dummy trek"

# (name, location, difficulty, days, start offset in days from today, status if upcoming)
# Past treks become Completed, a trek running today becomes Ongoing.
TREKS = [
    ("Triund Trek", "Dharamshala", "Easy", 2, -330, None),
    ("Kedarkantha Trek", "Uttarakhand", "Moderate", 6, -300, None),
    ("Hampta Pass", "Manali", "Moderate", 5, -270, None),
    ("Chadar Trek", "Ladakh", "Hard", 9, -240, None),
    ("Nag Tibba", "Mussoorie", "Easy", 2, -210, None),
    ("Brahmatal Trek", "Uttarakhand", "Moderate", 6, -180, None),
    ("Sandakphu Trek", "Darjeeling", "Moderate", 6, -150, None),
    ("Valley of Flowers", "Chamoli", "Easy", 6, -120, None),
    ("Pin Parvati Pass", "Kullu", "Hard", 11, -90, None),
    ("Kheerganga Trek", "Kasol", "Easy", 2, -60, None),
    ("Bhrigu Lake", "Manali", "Moderate", 4, -35, None),
    ("Dayara Bugyal", "Uttarkashi", "Easy", 5, -14, None),
    ("Kuari Pass", "Joshimath", "Moderate", 6, -2, None),
    ("Har Ki Dun", "Uttarakhand", "Moderate", 7, 10, "Closed"),
    ("Beas Kund", "Manali", "Easy", 4, 20, "Open"),
    ("Goechala Trek", "Sikkim", "Hard", 10, 30, "Open"),
    ("Rupin Pass", "Himachal", "Hard", 8, 45, "Open"),
    ("Markha Valley", "Ladakh", "Moderate", 8, 60, "Open"),
    ("Kashmir Great Lakes", "Sonamarg", "Moderate", 7, 75, "Pending"),
    ("Stok Kangri Base", "Ladakh", "Hard", 9, 90, "Pending"),
]


def seed_dummy_data():
    """Idempotent dummy staff, trekkers, treks and bookings for demos."""
    if _already_seeded():
        return
    rng = random.Random(42)  # fixed seed: same data on every machine
    password_hash = generate_password_hash(DUMMY_PASSWORD)  # hash once, reuse
    staff = _seed_staff(password_hash)
    trekkers = _seed_trekkers(password_hash)
    treks = _seed_treks(staff, rng)
    _seed_bookings(trekkers, treks, rng)


def _already_seeded():
    users = User.query.filter(User.email.like("dummy\\_%", escape="\\")).count()
    treks = Trek.query.filter_by(description=TREK_NOTE).count()
    if users < DUMMY_USERS + DUMMY_STAFF or treks < len(TREKS):
        return False
    return _dummy_bookings_query().count() > 0


def _dummy_bookings_query():
    return Booking.query.join(Trek, Booking.trek_id == Trek.id).filter(
        Trek.description == TREK_NOTE
    )


def _get_or_create_user(email, name, role, phone, password_hash):
    user = User.query.filter_by(email=email).first()
    if user:
        return user
    user = User(name=name, email=email, role=role, phone=phone, password_hash=password_hash)
    db.session.add(user)
    return user


def _seed_staff(password_hash):
    staff = []
    for n in range(1, DUMMY_STAFF + 1):
        user = _get_or_create_user(
            f"dummy_staff_{n}@{DOMAIN}", f"Dummy Staff {n}", "staff", f"97000000{n:02d}", password_hash
        )
        db.session.flush()
        if not user.staff_profile:
            db.session.add(
                StaffProfile(user_id=user.id, contact_details="Seeded dummy staff", status="active")
            )
        staff.append(user)
    db.session.commit()
    return staff


def _seed_trekkers(password_hash):
    trekkers = []
    for n in range(1, DUMMY_USERS + 1):
        trekkers.append(
            _get_or_create_user(
                f"dummy_person_{n}@{DOMAIN}", f"Dummy Person {n}", "trekker", f"98000000{n:02d}", password_hash
            )
        )
    db.session.commit()
    return trekkers


def _trek_status(start, end, upcoming_status):
    today = date.today()
    if end < today:
        return "Completed"
    if start <= today:
        return "Ongoing"
    return upcoming_status


def _seed_treks(staff, rng):
    treks = []
    today = date.today()
    for i, (name, location, difficulty, days, offset, upcoming_status) in enumerate(TREKS):
        trek = Trek.query.filter_by(name=name, description=TREK_NOTE).first()
        if not trek:
            start = today + timedelta(days=offset)
            end = start + timedelta(days=days - 1)
            trek = Trek(
                name=name,
                location=location,
                difficulty=difficulty,
                duration_days=days,
                available_slots=rng.randint(20, 30),  # capacity; bookings reduce it below
                description=TREK_NOTE,
                assigned_staff_id=staff[i % len(staff)].id,  # round-robin over dummy staff
                status=_trek_status(start, end, upcoming_status),
                start_date=start,
                end_date=end,
            )
            db.session.add(trek)
        treks.append(trek)
    db.session.commit()
    return treks


def _booking_outcome(trek, rng):
    """Return (status, payment_status) following the app's booking rules."""
    if rng.random() < 0.2:
        return "Cancelled", ("Refunded" if rng.random() < 0.5 else "Pending")
    if trek.status == "Completed":
        return "Completed", "Paid"
    return "Booked", ("Paid" if rng.random() < 0.6 else "Pending")


def _seed_bookings(trekkers, treks, rng):
    if _dummy_bookings_query().count() > 0:
        return
    bookable = [t for t in treks if t.status != "Pending"]
    now = datetime.now(timezone.utc)
    for user in trekkers:
        for trek in rng.sample(bookable, rng.randint(1, 4)):
            status, payment = _booking_outcome(trek, rng)
            takes_seat = status in ("Booked", "Completed")
            if takes_seat and trek.available_slots < 1:
                continue
            booked_on = datetime.combine(trek.start_date, time(10, 0), tzinfo=timezone.utc)
            booked_on = min(booked_on - timedelta(days=rng.randint(5, 45)), now)
            db.session.add(
                Booking(
                    user_id=user.id,
                    trek_id=trek.id,
                    status=status,
                    payment_status=payment,
                    booking_date=booked_on,
                )
            )
            if takes_seat:
                trek.available_slots -= 1
    db.session.commit()
