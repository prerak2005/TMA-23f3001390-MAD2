from app.models import Trek
from tests.conftest import auth_header


def make_open_trek(client, admin_token, slots=3):
    res = client.post(
        "/api/admin/treks",
        headers=auth_header(admin_token),
        json={
            "name": "Rule Peak",
            "location": "Leh",
            "difficulty": "Easy",
            "duration_days": 2,
            "available_slots": slots,
            "status": "Open",
            "start_date": "2030-07-01",
            "end_date": "2030-07-02",
        },
    )
    assert res.status_code == 201
    return res.get_json()["id"]


def test_cannot_cancel_after_trek_started(client, admin_token, trekker_token):
    trek_id = make_open_trek(client, admin_token)
    book = client.post(f"/api/user/treks/{trek_id}/book", headers=auth_header(trekker_token))
    booking_id = book.get_json()["id"]
    assert book.get_json()["can_cancel"] is True

    started = client.put(
        f"/api/admin/treks/{trek_id}", headers=auth_header(admin_token), json={"status": "Ongoing"}
    )
    assert started.status_code == 200

    cancel = client.patch(f"/api/user/bookings/{booking_id}/cancel", headers=auth_header(trekker_token))
    assert cancel.status_code == 400
    mine = client.get("/api/user/bookings", headers=auth_header(trekker_token)).get_json()
    assert [b["can_cancel"] for b in mine if b["id"] == booking_id] == [False]


def test_staff_rebook_needs_a_free_slot(app, client, staff_token):
    dash = client.get("/api/staff/dashboard", headers=auth_header(staff_token)).get_json()
    trek_id = dash["treks"][0]["id"]
    people = client.get(f"/api/staff/treks/{trek_id}/participants", headers=auth_header(staff_token)).get_json()
    booking_id = people[0]["booking_id"] if isinstance(people, list) else people["participants"][0]["booking_id"]
    url = f"/api/staff/treks/{trek_id}/participants/{booking_id}"

    def slots():
        with app.app_context():
            return Trek.query.get(trek_id).available_slots

    before = slots()
    assert client.patch(url, headers=auth_header(staff_token), json={"status": "Cancelled"}).status_code == 200
    assert slots() == before + 1

    # Fill the trek, then re-booking the cancelled person must be refused
    client.patch(f"/api/staff/treks/{trek_id}", headers=auth_header(staff_token), json={"available_slots": 0})
    full = client.patch(url, headers=auth_header(staff_token), json={"status": "Booked"})
    assert full.status_code == 400
    assert slots() == 0

    client.patch(f"/api/staff/treks/{trek_id}", headers=auth_header(staff_token), json={"available_slots": 1})
    assert client.patch(url, headers=auth_header(staff_token), json={"status": "Booked"}).status_code == 200
    assert slots() == 0
