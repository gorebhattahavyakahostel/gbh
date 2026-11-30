import pytest
import mongomock
from app import create_app
from app.extensions import mongo
from app.seed import seed_database
from app.config import Config

@pytest.fixture(scope="session")
def app():
    # Force mongomock for clean isolated testing
    mongo._client = mongomock.MongoClient()
    mongo._db = mongo._client["gbh_test_db"]
    mongo.is_mock = True
    
    flask_app = create_app()
    flask_app.config.update({
        "TESTING": True,
        "DEBUG": False,
        "SECRET_KEY": "test_secret_key",
        "JWT_SECRET_KEY": "test_jwt_secret"
    })
    
    with flask_app.app_context():
        seed_database()
        mongo.db.settings.update_one(
            {"key": "system_config"},
            {"$set": {"reductions_locked": False}},
            upsert=True
        )
        yield flask_app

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
    from app.common.security import _rate_limit_cache
    _rate_limit_cache.clear()
    mongo.db.users.update_one(
        {"email": "rep206@gbh.local"},
        {"$set": {"is_active": True, "failed_login_attempts": 0, "lockout_until": None}}
    )
    mongo.db.rooms.update_one({"room_number": 206}, {"$set": {"is_current_active": True}})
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
    from app.common.security import _rate_limit_cache
    _rate_limit_cache.clear()
    res = client.post("/api/v1/auth/login", json={
        "email": "shrikrishna.hegde.102@gbh.local",
        "password": "Student@GBH2026!"
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]

@pytest.fixture
def student2_token(client):
    from app.common.security import _rate_limit_cache
    _rate_limit_cache.clear()
    res = client.post("/api/v1/auth/login", json={
        "email": "tejas.bhat.102@gbh.local",
        "password": "Student@GBH2026!"
    })
    assert res.status_code == 200
    return res.get_json()["data"]["token"]
