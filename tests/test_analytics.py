from tests.conftest import auth_header


def create_open_trek(client, admin_token, name="Chart Peak"):
    res = client.post(
        "/api/admin/treks",
        headers=auth_header(admin_token),
        json={
            "name": name,
            "location": "Manali",
            "difficulty": "Moderate",
            "duration_days": 3,
            "available_slots": 5,
            "status": "Open",
            "start_date": "2030-05-01",
            "end_date": "2030-05-03",
        },
    )
    assert res.status_code == 201
    return res.get_json()["id"]


def test_public_stats_no_auth_and_no_sensitive_data(client, admin_token):
    create_open_trek(client, admin_token)
    res = client.get("/api/public/stats")
    assert res.status_code == 200
    body = res.get_json()
    for key in ("total_treks", "popular_treks", "monthly_participation", "upcoming_treks"):
        assert key in body
    assert body["upcoming_treks"][0]["fee"] == 3 * 1500
    text = res.get_data(as_text=True)
    assert "@" not in text
    assert "email" not in text


def test_admin_analytics_requires_admin(client, admin_token, trekker_token):
    res = client.get("/api/admin/analytics", headers=auth_header(admin_token))
    assert res.status_code == 200
    body = res.get_json()
    for key in (
        "popular_treks",
        "participation_by_trek",
        "booking_trends",
        "monthly_participation",
        "difficulty_breakdown",
        "payment_summary",
    ):
        assert key in body
    assert len(body["booking_trends"]["labels"]) == 12

    forbidden = client.get("/api/admin/analytics", headers=auth_header(trekker_token))
    assert forbidden.status_code == 403


def test_payment_simulation_flow(client, admin_token, trekker_token):
    trek_id = create_open_trek(client, admin_token)
    book = client.post(f"/api/user/treks/{trek_id}/book", headers=auth_header(trekker_token))
    assert book.status_code == 201
    booking = book.get_json()
    assert booking["payment_status"] == "Pending"
    assert booking["fee"] == 4500

    pay = client.post(
        f"/api/user/bookings/{booking['id']}/pay", headers=auth_header(trekker_token)
    )
    assert pay.status_code == 200
    assert pay.get_json()["payment_status"] == "Paid"
    assert pay.get_json()["transaction_ref"].startswith("SIM-")

    again = client.post(
        f"/api/user/bookings/{booking['id']}/pay", headers=auth_header(trekker_token)
    )
    assert again.status_code == 409

    summary = client.get("/api/admin/analytics", headers=auth_header(admin_token))
    assert summary.get_json()["payment_summary"]["paid"] >= 1
    assert summary.get_json()["payment_summary"]["revenue"] >= 4500

    cancel = client.patch(
        f"/api/user/bookings/{booking['id']}/cancel", headers=auth_header(trekker_token)
    )
    assert cancel.get_json()["payment_status"] == "Refunded"

    # Cancelled booking cannot be paid
    paid_cancelled = client.post(
        f"/api/user/bookings/{booking['id']}/pay", headers=auth_header(trekker_token)
    )
    assert paid_cancelled.status_code == 400


def test_cannot_pay_other_users_booking(client, admin_token, trekker_token):
    trek_id = create_open_trek(client, admin_token)
    book = client.post(f"/api/user/treks/{trek_id}/book", headers=auth_header(trekker_token))
    booking_id = book.get_json()["id"]

    client.post(
        "/api/auth/register",
        json={"name": "Other", "email": "other@test.com", "password": "Other@123"},
    )
    login = client.post(
        "/api/auth/login", json={"email": "other@test.com", "password": "Other@123"}
    )
    other_token = login.get_json()["access_token"]

    res = client.post(f"/api/user/bookings/{booking_id}/pay", headers=auth_header(other_token))
    assert res.status_code == 404
