from app.config import Config
"""
Regression tests for bugs found when reviewing mess sessions, monthly rotation and the
monthly archive scheduler. Each test runs on its own freshly seeded in-memory database.
"""
from datetime import datetime, timedelta, timezone

import mongomock
import pytest

from app.extensions import mongo
from app.rotations.session_service import get_current_active_session, next_period_str, process_pending_monthly_rotation
from app.seed import seed_database

ADMIN = ("admin@gbh.local", Config.DEMO_PASSWORD)
REP206 = ("rep206@gbh.local", Config.DEMO_PASSWORD)


@pytest.fixture
def fresh_db(app):
    saved = (mongo._client, mongo._db)
    mongo._client = mongomock.MongoClient()
    mongo._db = mongo._client["gbh_sessions_review_db"]
    seed_database()
    yield mongo.db
    mongo._client, mongo._db = saved


def token_for(client, email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.get_json()
    return res.get_json()["data"]["token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def _reduction(student_id, period, status, **extra):
    return {"student_id": student_id, "student_name": student_id, "billing_period": period,
            "from_date": f"{period}-10", "to_date": f"{period}-15", "total_days": 4,
            "status": status, "reason": "Trip", "submitted_at": datetime.now(timezone.utc), **extra}


def test_mess_rep_still_sees_requests_from_before_sessions_and_earlier_sessions(client, fresh_db):
    rep = token_for(client, *REP206)
    session = get_current_active_session()
    period = session["billing_period"]
    fresh_db.reductions.insert_many([
        # submitted before mess sessions existed: no session tag at all
        _reduction("LEGACY-PENDING", period, "pending", mess_room_number=206),
        # still pending from an earlier session of this month (e.g. before a manual assignment)
        _reduction("EARLIER-PENDING", period, "pending", mess_session_id="MS-OLD-SESSION"),
        # already decided in an earlier session: stays with that session
        _reduction("EARLIER-DECIDED", period, "approved", mess_session_id="MS-OLD-SESSION"),
        _reduction("THIS-SESSION", period, "pending", mess_session_id=session["session_id"]),
    ])
    res = client.get("/api/v1/reductions", headers=auth(rep))
    assert res.status_code == 200, res.get_json()
    visible = {r["student_id"] for r in res.get_json()["data"]}
    assert {"LEGACY-PENDING", "EARLIER-PENDING", "THIS-SESSION"} <= visible
    assert "EARLIER-DECIDED" not in visible

    dashboard = client.get("/api/v1/mess/dashboard", headers=auth(rep)).get_json()["data"]
    assert dashboard["pending_reductions"] == 3


def test_scheduler_tick_rejects_revoked_admin_tokens(client, fresh_db):
    admin = token_for(client, *ADMIN)
    # A password change revokes older tokens everywhere, including the scheduler endpoint
    fresh_db.users.update_one({"email": ADMIN[0]},
                              {"$set": {"password_changed_at": datetime.now(timezone.utc) + timedelta(minutes=5)}})
    assert client.post("/api/v1/monthly-archives/scheduler/tick", headers=auth(admin), json={}).status_code == 401

    fresh_db.users.update_one({"email": ADMIN[0]}, {"$unset": {"password_changed_at": ""}, "$set": {"is_active": False}})
    assert client.post("/api/v1/monthly-archives/scheduler/tick", headers=auth(admin), json={}).status_code == 401

    rep = token_for(client, *REP206)
    assert client.post("/api/v1/monthly-archives/scheduler/tick", headers=auth(rep), json={}).status_code == 403


def test_rotation_recovers_from_a_lock_left_by_a_crash(fresh_db):
    session = get_current_active_session()
    target = next_period_str(session["billing_period"])
    fresh_db.monthly_rotation_locks.insert_one({
        "_id": f"auto_month:{target}", "period": target, "status": "processing",
        "started_at": datetime.now(timezone.utc) - timedelta(hours=1),
    })
    result = process_pending_monthly_rotation(reference_period=target)
    assert result["rotated"] is True, result
    assert get_current_active_session()["billing_period"] == target
    assert fresh_db.monthly_rotation_locks.find_one({"_id": f"auto_month:{target}"})["status"] == "completed"


def test_rotation_does_not_steal_a_lock_that_is_still_running(fresh_db):
    session = get_current_active_session()
    target = next_period_str(session["billing_period"])
    fresh_db.monthly_rotation_locks.insert_one({
        "_id": f"auto_month:{target}", "period": target, "status": "processing",
        "started_at": datetime.now(timezone.utc),
    })
    result = process_pending_monthly_rotation(reference_period=target)
    assert result["rotated"] is False
    assert get_current_active_session()["session_id"] == session["session_id"]
