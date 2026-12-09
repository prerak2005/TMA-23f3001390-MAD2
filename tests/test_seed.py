from collections import Counter

from app.models import Booking, Trek, User
from app.seed_dummy import DUMMY_PASSWORD, DUMMY_STAFF, DUMMY_USERS, TREK_NOTE, TREKS, seed_dummy_data
from tests.conftest import TestConfig


def make_seeded_app(tmp_path):
    from app import create_app

    class SeedConfig(TestConfig):
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + str(tmp_path / "seed.db").replace("\\", "/")
        SEED_DUMMY_DATA = True

    return create_app(SeedConfig)


def counts():
    return (
        User.query.filter(User.email.like("dummy\\_person\\_%", escape="\\")).count(),
        User.query.filter(User.email.like("dummy\\_staff\\_%", escape="\\")).count(),
        Trek.query.filter_by(description=TREK_NOTE).count(),
        Booking.query.count(),
    )


def test_dummy_seed_creates_consistent_data(tmp_path):
    app = make_seeded_app(tmp_path)
    with app.app_context():
        persons, staff, treks, bookings = counts()
        assert persons == DUMMY_USERS
        assert staff == DUMMY_STAFF
        assert treks == len(TREKS)
        assert bookings > DUMMY_USERS

        for user in User.query.filter(User.email.like("dummy\\_staff\\_%", escape="\\")):
            assert user.role == "staff" and user.staff_profile is not None

        dummy_treks = Trek.query.filter_by(description=TREK_NOTE).all()
        for trek in dummy_treks:
            assert trek.available_slots >= 0
            assert trek.assigned_staff.email.startswith("dummy_staff_")

        pairs = Counter((b.user_id, b.trek_id) for b in Booking.query.all())
        assert max(pairs.values()) == 1

        # Pending treks are not open, so nobody booked them
        for trek in dummy_treks:
            if trek.status == "Pending":
                assert not trek.bookings

        # Running the seed again adds nothing
        before = counts()
        seed_dummy_data()
        assert counts() == before

    client = app.test_client()
    for email in ("dummy_person_1@tma.local", "dummy_staff_1@tma.local"):
        res = client.post("/api/auth/login", json={"email": email, "password": DUMMY_PASSWORD})
        assert res.status_code == 200
