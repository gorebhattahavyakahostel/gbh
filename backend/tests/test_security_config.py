"""
Security regressions: public fallback secrets, the in-memory database fallback, and demo
accounts with published passwords must never reach a production deployment.
"""
import logging

import mongomock
import pytest

from app import create_app
from app.common.security import verify_password
from app.config import Config
from app.extensions import mongo
from app.seed import seed_database


class ProductionConfig(Config):
    TESTING = False
    DEBUG = False
    USE_MOCK_DB = False


def test_production_refuses_to_start_with_public_fallback_secrets(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "fallback_gbh_jwt_key")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-real-long-random-secret-value")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_app(ProductionConfig)


def test_production_refuses_the_env_example_placeholders(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "a-real-long-random-jwt-secret-value")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "change_this_to_a_cryptographically_secure_random_string")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(ProductionConfig)


def test_demo_data_defaults_off_for_a_real_database(monkeypatch):
    from app.seed import _demo_data_enabled
    monkeypatch.setattr(Config, "DEBUG", False)
    monkeypatch.setattr(Config, "SEED_DEMO_DATA", None)
    monkeypatch.setattr(mongo, "is_mock", False)
    assert _demo_data_enabled() is False
    monkeypatch.setattr(mongo, "is_mock", True)
    assert _demo_data_enabled() is True
    monkeypatch.setattr(Config, "SEED_DEMO_DATA", "false")
    assert _demo_data_enabled() is False


@pytest.fixture
def real_looking_db(app, monkeypatch):
    """A brand-new database seeded as production would be (no demo data)."""
    saved = (mongo._client, mongo._db)
    mongo._client = mongomock.MongoClient()
    mongo._db = mongo._client["gbh_production_like"]
    monkeypatch.setattr(Config, "SEED_DEMO_DATA", "false")
    yield mongo.db
    mongo._client, mongo._db = saved


def test_new_production_database_has_no_published_passwords(real_looking_db, monkeypatch, caplog):
    monkeypatch.setattr(Config, "ADMIN_INITIAL_PASSWORD", "")
    with caplog.at_level(logging.WARNING):
        seed_database()
    admin = real_looking_db.users.find_one({"email": "admin@gbh.local"})
    assert admin and not verify_password(admin["password_hash"], Config.DEMO_PASSWORD)
    assert "Created the first Admin account" in caplog.text
    # No demo representative/students/expenses with public passwords
    assert real_looking_db.users.count_documents({"role": {"$ne": "admin"}}) == 0
    assert real_looking_db.students.count_documents({}) == 0
    assert real_looking_db.monthly_expenses.count_documents({}) == 0


def test_initial_admin_password_comes_from_the_environment(real_looking_db, monkeypatch):
    monkeypatch.setattr(Config, "ADMIN_INITIAL_PASSWORD", "Warden#Initial2026")
    seed_database()
    admin = real_looking_db.users.find_one({"email": "admin@gbh.local"})
    assert verify_password(admin["password_hash"], "Warden#Initial2026")


@pytest.mark.parametrize("debug, expected", [("False", "False"), ("True", "True")])
def test_in_memory_fallback_is_off_unless_debug_or_enabled(debug, expected, tmp_path):
    # A separate process, so this test's environment can't leak into the loaded Config.
    # load_dotenv() never overrides variables that are already set.
    import os
    import subprocess
    import sys
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = {k: v for k, v in os.environ.items() if k != "MONGO_ALLOW_MOCK_FALLBACK"}
    env.update(DEBUG=debug, MONGO_ALLOW_MOCK_FALLBACK="")
    env.pop("MONGO_ALLOW_MOCK_FALLBACK")
    out = subprocess.run(
        [sys.executable, "-c", "from app.config import Config; print(Config.MONGO_ALLOW_MOCK_FALLBACK)"],
        cwd=backend, env=env, capture_output=True, text=True, check=True,
    ).stdout.strip()
    if os.path.exists(os.path.join(backend, ".env")):
        with open(os.path.join(backend, ".env"), encoding="utf-8") as fh:
            if any(line.strip().startswith("MONGO_ALLOW_MOCK_FALLBACK") for line in fh):
                pytest.skip("the local .env sets MONGO_ALLOW_MOCK_FALLBACK explicitly")
    assert out == expected
