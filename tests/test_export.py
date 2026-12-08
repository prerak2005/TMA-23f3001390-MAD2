from tests.conftest import auth_header


def test_export_history_uses_user_id_identity(client, trekker_token):
    res = client.post(
        "/api/user/exports/history.csv",
        headers=auth_header(trekker_token),
    )
    assert res.status_code == 202, res.get_json()
    body = res.get_json()
    assert body["id"]
    assert body["status"] in ("pending", "completed", "running")


def test_staff_cannot_start_user_export(client, staff_token):
    res = client.post(
        "/api/user/exports/history.csv",
        headers=auth_header(staff_token),
    )
    assert res.status_code == 403
