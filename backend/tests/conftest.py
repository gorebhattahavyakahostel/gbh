import pytest
from app import create_app
from app.extensions import mongo
from app.seed import seed_database
from app.config import Config
from app.common.security import _rate_limit_cache


class MockDBConfig(Config):
    TESTING = True
    DEBUG = False
    # Always use an isolated in-memory database. Previously create_app() reconnected to
    # MONGO_URI after the fixture installed mongomock, so a developer whose .env pointed at
    # Atlas would have run these destructive tests against the real database.
    USE_MOCK_DB = True
    MONGO_DB_NAME = "gbh_test_db"


@pytest.fixture(scope="session")
def app():
    # Never send real e-mail from tests, even when the developer's .env configures SMTP
    # (send_email reads the class-level Config, so patch it there).
    Config.SMTP_HOST = ""
    flask_app = create_app(MockDBConfig)
    assert mongo.is_mock, "Tests must run against the in-memory database"

    with flask_app.app_context():
        seed_database()
        yield flask_app


@pytest.fixture(autouse=True)
def clear_rate_limits():
    """Login / OTP throttles are process-wide; keep tests independent of each other."""
    _rate_limit_cache.clear()
    yield
    _rate_limit_cache.clear()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def admin_token(client):
    res = client.post("/api/v1/auth/login", json={
        "email": "admin@gbh.local",
        "password": "Admin@GBH2026!"
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]

@pytest.fixture
def active_rep_token(client):
    res = client.post("/api/v1/auth/login", json={
        "email": "rep206@gbh.local",
        "password": "MessRep@206!"
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]

@pytest.fixture
def inactive_rep_token(client):
    from app.common.security import generate_jwt_token
    user = mongo.db.users.find_one({"email": "rep205@gbh.local"})
    return generate_jwt_token({
        "sub": str(user["_id"]),
        "email": user["email"],
        "role": user["role"],
        "name": user.get("name", ""),
        "assigned_room": user.get("assigned_room")
    })

@pytest.fixture
def student1_token(client):
    res = client.post("/api/v1/auth/login", json={
        "email": "aarav.sharma@gbh.local",
        "password": "Student@GBH001!"
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]

@pytest.fixture
def student2_token(client):
    res = client.post("/api/v1/auth/login", json={
        "email": "rohan.verma@gbh.local",
        "password": "Student@GBH002!"
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]
