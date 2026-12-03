import pytest
from app import create_app
from app.extensions import mongo
from app.seed import seed_database
from app.config import Config
from app.common.security import _rate_limit_cache
import secrets

# Demo/test accounts get a fresh random password on every run (none is written in the code)
Config.DEMO_PASSWORD = "T" + secrets.token_urlsafe(12) + "a1!"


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
    # Never send real e-mail from tests, even when the developer's .env configures Brevo/SMTP
    # (send_email reads the class-level Config, so patch it there).
    Config.SMTP_HOST = ""
    Config.BREVO_API_KEY = ""
    flask_app = create_app(MockDBConfig)
    assert mongo.is_mock, "Tests must run against the in-memory database"

    with flask_app.app_context():
        seed_database()
        mongo.db.settings.update_one(
            {"key": "system_config"},
            {"$set": {"reductions_locked": False}},
            upsert=True
        )
        _create_test_residents()
        yield flask_app


def _create_test_residents():
    """
    Students used by student1_token / student2_token. They previously existed only in a
    developer's real database (the old fixture connected to MONGO_URI), so every isolated
    test run failed with 14 setup errors.
    """
    from datetime import datetime, timezone
    from app.common.security import hash_password
    from app.common.decimal_util import to_decimal128

    now_utc = datetime.now(timezone.utc)
    residents = [
        ("GBH-TEST-102A", "Shrikrishna Hegde", "shrikrishna.hegde.102@gbh.local", "9876501021"),
        ("GBH-TEST-102B", "Tejas Bhat", "tejas.bhat.102@gbh.local", "9876501022"),
    ]
    for student_id, name, email, mobile in residents:
        if mongo.db.students.find_one({"email": email}):
            continue
        mongo.db.students.insert_one({
            "student_id": student_id, "name": name, "email": email, "mobile": mobile,
            "hostel_room_number": 102, "joining_date": "2026-01-10",
            "monthly_rent": to_decimal128("1200.00"), "account_status": "active",
            "created_at": now_utc, "updated_at": now_utc,
        })
        mongo.db.users.insert_one({
            "email": email, "password_hash": hash_password(Config.DEMO_PASSWORD),
            "role": "student", "student_id": student_id, "name": name, "is_active": True,
            "created_at": now_utc, "updated_at": now_utc,
        })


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
        "password": Config.DEMO_PASSWORD
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]

@pytest.fixture
def active_rep_token(client):
    from app.common.security import _rate_limit_cache
    _rate_limit_cache.clear()
    mongo.db.users.update_one(
        {"email": "rep206@gbh.local"},
        {"$set": {"is_active": True, "failed_login_attempts": 0, "lockout_until": None}}
    )
    mongo.db.rooms.update_one({"room_number": 206}, {"$set": {"is_current_active": True}})
    res = client.post("/api/v1/auth/login", json={
        "email": "rep206@gbh.local",
        "password": Config.DEMO_PASSWORD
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
    from app.common.security import _rate_limit_cache
    _rate_limit_cache.clear()
    res = client.post("/api/v1/auth/login", json={
        "email": "shrikrishna.hegde.102@gbh.local",
        "password": Config.DEMO_PASSWORD
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]

@pytest.fixture
def student2_token(client):
    from app.common.security import _rate_limit_cache
    _rate_limit_cache.clear()
    res = client.post("/api/v1/auth/login", json={
        "email": "tejas.bhat.102@gbh.local",
        "password": Config.DEMO_PASSWORD
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]
