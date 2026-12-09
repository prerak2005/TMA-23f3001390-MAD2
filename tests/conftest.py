import os
import sys

import pytest

# Repo root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from config import Config


class TestConfig(Config):
    TESTING = True
    CELERY_TASK_ALWAYS_EAGER = True
    # Disable Redis cache in tests (eager Celery runs in-process)
    CACHE_REDIS_URL = ""
    # Keep test data small and known
    SEED_DUMMY_DATA = False
    CELERY_BROKER_URL = "memory://"
    CELERY_RESULT_BACKEND = "cache+memory://"


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test.db"
    TestConfig.SQLALCHEMY_DATABASE_URI = "sqlite:///" + str(db_file).replace("\\", "/")
    from app import create_app

    application = create_app(TestConfig)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_token(client):
    res = client.post(
        "/api/auth/login",
        json={"email": "admin@tma.local", "password": "Admin@123"},
    )
    assert res.status_code == 200
    return res.get_json()["access_token"]


@pytest.fixture()
def trekker_token(client):
    res = client.post(
        "/api/auth/login",
        json={"email": "demo.trekker@test.com", "password": "Trek@123"},
    )
    assert res.status_code == 200
    return res.get_json()["access_token"]


@pytest.fixture()
def staff_token(client):
    res = client.post(
        "/api/auth/login",
        json={"email": "staff1@test.com", "password": "Staff@123"},
    )
    assert res.status_code == 200
    return res.get_json()["access_token"]


def auth_header(token):
    return {"Authorization": "Bearer " + token}
