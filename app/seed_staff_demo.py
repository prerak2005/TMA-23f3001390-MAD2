from app import db
from app.models import Booking, StaffProfile, Trek, User

STAFF_EMAIL = "staff1@test.com"
STAFF_PASSWORD = "Staff@123"
TREKKER_EMAIL = "demo.trekker@test.com"
TREKKER_PASSWORD = "Trek@123"


def seed_staff_demo():
    """Idempotent demo staff, assigned trek, and one booked trekker."""
    staff = User.query.filter_by(email=STAFF_EMAIL).first()
    if not staff:
        staff = User(name="Staff One", email=STAFF_EMAIL, role="staff")
        staff.set_password(STAFF_PASSWORD)
        db.session.add(staff)
        db.session.flush()
        db.session.add(StaffProfile(user_id=staff.id, contact_details="Demo staff", status="active"))
        db.session.commit()
    elif not staff.staff_profile:
        db.session.add(StaffProfile(user_id=staff.id, contact_details="Demo staff", status="active"))
        db.session.commit()

    trek = Trek.query.filter_by(assigned_staff_id=staff.id).first()
    if not trek:
        trek = Trek(
            name="Demo Ridge Trek",
            location="Manali",
            difficulty="Moderate",
            duration_days=3,
            available_slots=10,
            description="Demo trek for staff dashboard",
            assigned_staff_id=staff.id,
            status="Open",
        )
        db.session.add(trek)
        db.session.commit()

    trekker = User.query.filter_by(email=TREKKER_EMAIL).first()
    if not trekker:
        trekker = User(name="Demo Trekker", email=TREKKER_EMAIL, role="trekker")
        trekker.set_password(TREKKER_PASSWORD)
        db.session.add(trekker)
        db.session.commit()

    booking = Booking.query.filter_by(user_id=trekker.id, trek_id=trek.id).first()
    if not booking:
        booking = Booking(user_id=trekker.id, trek_id=trek.id, status="Booked")
        db.session.add(booking)
        db.session.commit()

    return staff
