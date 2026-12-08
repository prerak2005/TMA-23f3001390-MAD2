from tests.conftest import auth_header


def test_book_and_cancel_open_trek(client, trekker_token, admin_token):
    # Create a fresh Open trek as admin
    create = client.post(
        "/api/admin/treks",
        headers=auth_header(admin_token),
        json={
            "name": "Test Peak",
            "location": "Leh",
            "difficulty": "Easy",
            "duration_days": 2,
            "available_slots": 3,
            "status": "Open",
            "start_date": "2030-06-01",
            "end_date": "2030-06-02",
        },
    )
    assert create.status_code == 201
    trek_id = create.get_json()["id"]

    book = client.post(
        f"/api/user/treks/{trek_id}/book",
        headers=auth_header(trekker_token),
    )
    assert book.status_code == 201
    booking_id = book.get_json()["id"]
    assert book.get_json()["status"] == "Booked"

    # Duplicate blocked
    again = client.post(
        f"/api/user/treks/{trek_id}/book",
        headers=auth_header(trekker_token),
    )
    assert again.status_code == 409

    cancel = client.patch(
        f"/api/user/bookings/{booking_id}/cancel",
        headers=auth_header(trekker_token),
    )
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "Cancelled"


def test_trek_end_before_start_rejected(client, admin_token):
    res = client.post(
        "/api/admin/treks",
        headers=auth_header(admin_token),
        json={
            "name": "Bad Dates",
            "location": "X",
            "difficulty": "Easy",
            "duration_days": 1,
            "available_slots": 1,
            "status": "Pending",
            "start_date": "2030-06-10",
            "end_date": "2030-06-01",
        },
    )
    assert res.status_code == 400
    assert "end_date" in res.get_json()["error"].lower()
