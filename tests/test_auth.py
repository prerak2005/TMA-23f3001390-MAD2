from tests.conftest import auth_header


def test_login_admin(client):
    res = client.post(
        "/api/auth/login",
        json={"email": "admin@tma.local", "password": "Admin@123"},
    )
    assert res.status_code == 200
    body = res.get_json()
    assert body["role"] == "admin"
    assert body["access_token"]


def test_register_requires_valid_email(client):
    res = client.post(
        "/api/auth/register",
        json={"name": "Bad", "email": "not-an-email", "password": "secret1"},
    )
    assert res.status_code == 400
    assert "email" in res.get_json()["error"].lower()


def test_register_requires_password_min_length(client):
    res = client.post(
        "/api/auth/register",
        json={"name": "Short", "email": "short@test.com", "password": "123"},
    )
    assert res.status_code == 400
    assert "password" in res.get_json()["error"].lower()


def test_register_and_login(client):
    res = client.post(
        "/api/auth/register",
        json={"name": "New Trekker", "email": "new@test.com", "password": "secret1"},
    )
    assert res.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": "new@test.com", "password": "secret1"},
    )
    assert login.status_code == 200
    assert login.get_json()["role"] == "trekker"


def test_role_forbidden(client, trekker_token):
    res = client.get("/api/admin/stats", headers=auth_header(trekker_token))
    assert res.status_code == 403
