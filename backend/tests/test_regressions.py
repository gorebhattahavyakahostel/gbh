"""
Regression tests for bugs found during the full repository review.
Every test runs against its own freshly seeded in-memory database.
"""
import time
from datetime import datetime, timezone, timedelta

import mongomock
import pytest
from bson import ObjectId

from app.common.security import hash_password, hash_otp, generate_jwt_token, decode_jwt_token, _rate_limit_cache
from app.common.timezone import get_current_billing_period
from app.config import Config
from app.extensions import mongo, _uses_tls
from app.seed import seed_database

ADMIN = ("admin@gbh.local", "Admin@GBH2026!")
REP206 = ("rep206@gbh.local", "MessRep@206!")
AARAV = ("aarav.sharma@gbh.local", "Student@GBH001!")
ROHAN = ("rohan.verma@gbh.local", "Student@GBH002!")
KARTHIK = ("karthik.nair@gbh.local", "Student@GBH003!")
VIKRAM = ("vikram.patel@gbh.local", "Student@GBH004!")


@pytest.fixture(autouse=True)
def fresh_db(app):
    saved = (mongo._client, mongo._db)
    mongo._client = mongomock.MongoClient()
    mongo._db = mongo._client["gbh_regression_db"]
    seed_database()
    yield
    mongo._client, mongo._db = saved


def login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def token_for(client, email, password):
    res = login(client, email, password)
    assert res.status_code == 200, res.get_json()
    return res.get_json()["data"]["token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def add_mess_rep(room, password):
    mongo.db.users.insert_one({
        "email": f"rep{room}@gbh.local", "password_hash": hash_password(password),
        "role": "mess_representative", "name": f"Room {room} Representative",
        "assigned_room": room, "is_active": True,
    })


def plant_otp(session_id, otp, field="hashed_otp"):
    """Stand-in for reading the e-mailed OTP: give an OTP session a known code."""
    mongo.db.otp_verifications.update_one({"session_id": session_id}, {"$set": {field: hash_otp(otp, session_id)}})


def create_pending_student(client, admin_token, email, mobile, room=104):
    res = client.post("/api/v1/students", headers=auth(admin_token), json={
        "name": "Pending Student", "email": email, "mobile": mobile, "hostel_room_number": room,
    })
    assert res.status_code == 201, res.get_json()
    return mongo.db.students.find_one({"email": email})


# ---------------------------------------------------------------- notifications / OTP leaks

def test_password_reset_otp_is_not_visible_to_other_students(client):
    karthik = token_for(client, *KARTHIK)
    assert client.post("/api/v1/auth/student/forgot-password", json={"email": AARAV[0]}).status_code == 200

    feed = client.get("/api/v1/notifications", headers=auth(karthik)).get_json()["data"]
    assert feed == []
    assert mongo.db.notifications.count_documents({"message": {"$regex": "OTP"}}) == 0


def test_students_only_see_and_mark_their_own_notifications(client):
    aarav = token_for(client, *AARAV)
    karthik = token_for(client, *KARTHIK)
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-10", "to_date": f"{period}-15", "reason": "Symposium",
    })
    assert res.status_code == 201

    aarav_feed = client.get("/api/v1/notifications", headers=auth(aarav)).get_json()["data"]
    karthik_feed = client.get("/api/v1/notifications", headers=auth(karthik)).get_json()["data"]
    assert len(aarav_feed) == 1 and karthik_feed == []

    notification_id = aarav_feed[0]["id"]
    assert client.post(f"/api/v1/notifications/{notification_id}/read", headers=auth(karthik)).status_code == 404
    assert client.post(f"/api/v1/notifications/{notification_id}/read", headers=auth(aarav)).status_code == 200


def test_admin_notifications_are_role_broadcasts(client):
    rep = token_for(client, *REP206)
    admin = token_for(client, *ADMIN)
    assert client.post("/api/v1/rotations/propose", headers=auth(rep), json={"upcoming_room": 207}).status_code == 200
    titles = [n["title"] for n in client.get("/api/v1/notifications", headers=auth(admin)).get_json()["data"]]
    assert "Upcoming Mess Room Proposed" in titles


def test_forgot_password_does_not_leak_activation_token(client):
    admin = token_for(client, *ADMIN)
    student = create_pending_student(client, admin, "pending@gbh.local", "9876500011")

    res = client.post("/api/v1/auth/student/forgot-password", json={"email": "pending@gbh.local"})
    body = res.get_json()
    assert res.status_code == 400
    assert body["errors"] == {"pending_activation": True}
    assert student["activation_token"] not in str(body)
    # A fresh activation link was e-mailed instead (creation e-mail + re-send)
    assert mongo.db.email_logs.count_documents({
        "recipient": "pending@gbh.local", "subject": "Activate Your GBH Student Account"
    }) == 2


def test_activation_otp_must_belong_to_the_same_student(client):
    admin = token_for(client, *ADMIN)
    attacker = create_pending_student(client, admin, "attacker@gbh.local", "9876500012")
    victim = create_pending_student(client, admin, "victim@gbh.local", "9876500013", room=105)

    res = client.post("/api/v1/auth/student-activation/send-otp", json={"token": attacker["activation_token"]})
    session_id = res.get_json()["data"]["session_id"]
    plant_otp(session_id, "123456")

    res = client.post("/api/v1/auth/student-activate", json={
        "token": victim["activation_token"], "session_id": session_id, "otp": "123456", "password": "Hijack@12345",
    })
    assert res.status_code == 400
    assert login(client, "victim@gbh.local", "Hijack@12345").status_code == 401

    res = client.post("/api/v1/auth/student-activate", json={
        "token": attacker["activation_token"], "session_id": session_id, "otp": "123456", "password": "Attacker@12345",
    })
    assert res.status_code == 200


def test_student_cannot_be_created_with_an_existing_login_email(client):
    admin = token_for(client, *ADMIN)
    res = client.post("/api/v1/students", headers=auth(admin), json={
        "name": "Not A Student", "email": REP206[0], "mobile": "9876500014", "hostel_room_number": 206,
    })
    assert res.status_code == 400


def test_otp_resend_cooldown_is_enforced(client):
    first = client.post("/api/v1/auth/student/forgot-password", json={"email": AARAV[0]})
    second = client.post("/api/v1/auth/student/forgot-password", json={"email": AARAV[0]})
    assert first.status_code == 200
    assert second.status_code == 429


def test_password_reset_revokes_existing_sessions(client):
    old_token = token_for(client, *AARAV)
    res = client.post("/api/v1/auth/student/forgot-password", json={"email": AARAV[0]})
    session_id = res.get_json()["data"]["session_id"]
    plant_otp(session_id, "111111")
    time.sleep(1.1)  # JWT "iat" has one-second resolution

    res = client.post("/api/v1/auth/student/reset-password", json={
        "session_id": session_id, "otp": "111111", "new_password": "NewPass@2026!",
    })
    assert res.status_code == 200
    assert client.get("/api/v1/students/me/dashboard", headers=auth(old_token)).status_code == 401

    new_token = token_for(client, AARAV[0], "NewPass@2026!")
    assert client.get("/api/v1/students/me/dashboard", headers=auth(new_token)).status_code == 200


# ---------------------------------------------------------------- login lockout

def test_lockout_expires_instead_of_crashing(client):
    for _ in range(Config.LOGIN_MAX_ATTEMPTS):
        assert login(client, VIKRAM[0], "wrong-password").status_code == 401

    _rate_limit_cache.clear()  # the in-memory 15-minute window has passed
    assert login(client, *VIKRAM).status_code == 403  # still locked out (was HTTP 500)

    mongo.db.users.update_one({"email": VIKRAM[0]}, {"$set": {
        "lockout_until": datetime.now(timezone.utc) - timedelta(minutes=1)
    }})
    _rate_limit_cache.clear()
    assert login(client, *VIKRAM).status_code == 200


# ---------------------------------------------------------------- seeding / restarts

def test_restart_does_not_undo_a_rotation(client):
    add_mess_rep(207, "MessRep@207!")
    admin = token_for(client, *ADMIN)
    res = client.post("/api/v1/rotations/admin-direct-rotation", headers=auth(admin), json={"new_room_number": 207})
    assert res.status_code == 200

    seed_database()  # create_app() runs this on every boot
    assert mongo.db.rooms.count_documents({"is_current_active": True}) == 1
    assert mongo.db.rooms.find_one({"is_current_active": True})["room_number"] == 207
    assert login(client, "rep207@gbh.local", "MessRep@207!").status_code == 200


def test_deleted_demo_student_is_not_recreated_on_restart(client):
    admin = token_for(client, *ADMIN)
    assert client.delete("/api/v1/students/GBH-2026-004", headers=auth(admin)).status_code == 200
    seed_database()
    assert mongo.db.students.find_one({"student_id": "GBH-2026-004"}) is None


# ---------------------------------------------------------------- settings / business rules

def test_admin_min_reduction_days_setting_is_enforced(client):
    admin = token_for(client, *ADMIN)
    aarav = token_for(client, *AARAV)
    assert client.put("/api/v1/admin/settings", headers=auth(admin), json={"min_reduction_days": 2}).status_code == 200

    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-10", "to_date": f"{period}-13", "reason": "Two day trip",
    })
    assert res.status_code == 201
    metrics = client.get("/api/v1/students/me/dashboard", headers=auth(aarav)).get_json()["data"]["metrics"]
    assert metrics["min_reduction_days"] == 2

    assert client.put("/api/v1/admin/settings", headers=auth(admin), json={"min_reduction_days": "abc"}).status_code == 400


def test_student_dashboard_counts_days_of_the_billing_month(client):
    aarav = token_for(client, *AARAV)
    mongo.db.billing_periods.update_many({}, {"$set": {"status": "completed"}})
    mongo.db.billing_periods.insert_one({"period": "2027-02", "status": "active"})
    metrics = client.get("/api/v1/students/me/dashboard", headers=auth(aarav)).get_json()["data"]["metrics"]
    assert metrics["billing_period"] == "2027-02"
    assert metrics["total_calendar_days"] == 28


def test_only_the_student_can_cancel_a_reduction(client):
    aarav = token_for(client, *AARAV)
    rep = token_for(client, *REP206)
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-10", "to_date": f"{period}-15", "reason": "Symposium",
    })
    request_id = res.get_json()["data"]["request_id"]
    assert client.post(f"/api/v1/reductions/{request_id}/cancel", headers=auth(rep)).status_code == 403
    assert client.post(f"/api/v1/reductions/{request_id}/cancel", headers=auth(aarav)).status_code == 200


def test_rep_cannot_change_closed_period_records(client):
    rep = token_for(client, *REP206)
    admin = token_for(client, *ADMIN)
    old_expense = mongo.db.monthly_expenses.insert_one({
        "room_number": 206, "billing_period": "2000-01", "expense_date": "2000-01-05",
        "category": "Milk", "description": "Old", "amount": 100, "history": [],
    }).inserted_id
    old_reduction = mongo.db.reductions.insert_one({
        "student_id": "GBH-2026-001", "student_name": "Aarav Sharma", "billing_period": "2000-01",
        "from_date": "2000-01-10", "to_date": "2000-01-13", "total_days": 4, "status": "approved",
    }).inserted_id

    res = client.put(f"/api/v1/expenses/{old_expense}", headers=auth(rep), json={"amount": "5", "reason": "fix"})
    assert res.status_code == 403
    res = client.post(f"/api/v1/reductions/{old_reduction}/decision", headers=auth(rep), json={"action": "rejected"})
    assert res.status_code == 403
    res = client.put(f"/api/v1/expenses/{old_expense}", headers=auth(admin), json={"amount": "5", "reason": "fix"})
    assert res.status_code == 200


def test_rep_cannot_record_an_expense_for_another_room(client):
    rep = token_for(client, *REP206)
    res = client.post("/api/v1/expenses", headers=auth(rep), data={
        "expense_date": f"{get_current_billing_period()}-05", "room_number": "301",
        "category": "Provisions", "description": "Rice", "amount": "100.00",
    })
    assert res.status_code == 201
    expense = mongo.db.monthly_expenses.find_one({"_id": ObjectId(res.get_json()["data"]["expense_id"])})
    assert expense["room_number"] == 206  # the request's room_number is ignored for reps


def test_admin_expense_requires_a_registered_room(client):
    admin = token_for(client, *ADMIN)
    res = client.post("/api/v1/expenses", headers=auth(admin), data={
        "expense_date": f"{get_current_billing_period()}-05", "room_number": "999",
        "category": "Provisions", "description": "Rice", "amount": "100.00",
    })
    assert res.status_code == 400


# ---------------------------------------------------------------- student profile edits

def test_deactivated_student_is_logged_out_and_blocked(client):
    admin = token_for(client, *ADMIN)
    aarav = token_for(client, *AARAV)
    res = client.put("/api/v1/students/GBH-2026-001", headers=auth(admin), json={"account_status": "inactive"})
    assert res.status_code == 200
    assert login(client, *AARAV).status_code == 403
    assert client.get("/api/v1/students/me/dashboard", headers=auth(aarav)).status_code == 401


def test_pending_student_status_cannot_be_forced_active(client):
    admin = token_for(client, *ADMIN)
    student = create_pending_student(client, admin, "pending2@gbh.local", "9876500015")
    res = client.put(f"/api/v1/students/{student['student_id']}", headers=auth(admin), json={"account_status": "active"})
    assert res.status_code == 400


def test_invalid_edit_does_not_burn_the_students_otp(client):
    rep = token_for(client, *REP206)
    session_id = client.post("/api/v1/students/GBH-2026-001/request-edit-otp", headers=auth(rep)).get_json()["data"]["session_id"]
    plant_otp(session_id, "654321")

    res = client.put("/api/v1/students/GBH-2026-001", headers=auth(rep), json={
        "mobile": "12345", "session_id": session_id, "otp": "654321",
    })
    assert res.status_code == 400  # used to report success and consume the OTP
    res = client.put("/api/v1/students/GBH-2026-001", headers=auth(rep), json={
        "mobile": "9812345699", "session_id": session_id, "otp": "654321",
    })
    assert res.status_code == 200
    assert mongo.db.students.find_one({"student_id": "GBH-2026-001"})["mobile"] == "9812345699"


def test_edit_otp_attempts_are_limited(client):
    rep = token_for(client, *REP206)
    session_id = client.post("/api/v1/students/GBH-2026-002/request-edit-otp", headers=auth(rep)).get_json()["data"]["session_id"]
    plant_otp(session_id, "654321")
    payload = {"mobile": "9812345698", "session_id": session_id}

    for _ in range(Config.OTP_MAX_ATTEMPTS):
        assert client.put("/api/v1/students/GBH-2026-002", headers=auth(rep), json={**payload, "otp": "000000"}).status_code == 400
    res = client.put("/api/v1/students/GBH-2026-002", headers=auth(rep), json={**payload, "otp": "654321"})
    assert res.status_code == 400
    assert "Maximum OTP" in res.get_json()["error"]


# ---------------------------------------------------------------- rotation workflow

def test_rotation_status_is_hidden_from_students(client):
    aarav = token_for(client, *AARAV)
    assert client.get("/api/v1/rotations/current-status", headers=auth(aarav)).status_code == 403


def test_next_room_can_start_its_own_rotation_cycle(client):
    add_mess_rep(207, "MessRep@207!")
    rep = token_for(client, *REP206)
    admin = token_for(client, *ADMIN)
    assert client.post("/api/v1/rotations/propose", headers=auth(rep), json={"upcoming_room": 207}).status_code == 200
    handover_id = client.post("/api/v1/rotations/handover", headers=auth(rep), json={}).get_json()["data"]["handover_id"]
    res = client.post(f"/api/v1/rotations/handover/{handover_id}/decision", headers=auth(admin),
                      json={"decision": "approved", "remarks": "Accounts verified"})
    assert res.status_code == 200

    rep207 = token_for(client, "rep207@gbh.local", "MessRep@207!")
    status = client.get("/api/v1/rotations/current-status", headers=auth(rep207)).get_json()["data"]
    assert status["current_active_room"] == 207
    assert status["latest_rotation"] is None  # previous room's approved cycle no longer blocks the UI
    assert client.post("/api/v1/rotations/propose", headers=auth(rep207), json={"upcoming_room": 301}).status_code == 200


def test_duplicate_handover_and_stale_approval_are_rejected(client):
    add_mess_rep(301, "MessRep@301!")
    rep = token_for(client, *REP206)
    admin = token_for(client, *ADMIN)
    assert client.post("/api/v1/rotations/propose", headers=auth(rep), json={"upcoming_room": 207}).status_code == 200
    handover_id = client.post("/api/v1/rotations/handover", headers=auth(rep), json={}).get_json()["data"]["handover_id"]
    assert client.post("/api/v1/rotations/handover", headers=auth(rep), json={}).status_code == 409
    assert client.post("/api/v1/rotations/propose", headers=auth(rep), json={"upcoming_room": 301}).status_code == 409

    # The Warden rotates directly before reviewing: the pending handover is superseded
    res = client.post("/api/v1/rotations/admin-direct-rotation", headers=auth(admin), json={"new_room_number": 301})
    assert res.status_code == 200
    decision = {"decision": "approved", "remarks": "Late review"}
    assert client.post(f"/api/v1/rotations/handover/{handover_id}/decision", headers=auth(admin), json=decision).status_code == 400

    # Even a stale handover still marked "submitted" (legacy data) cannot re-activate a room
    mongo.db.handover_records.update_one({"_id": ObjectId(handover_id)}, {"$set": {"status": "submitted"}})
    assert client.post(f"/api/v1/rotations/handover/{handover_id}/decision", headers=auth(admin), json=decision).status_code == 409
    assert mongo.db.rooms.find_one({"is_current_active": True})["room_number"] == 301


# ---------------------------------------------------------------- serialisation / robustness

def test_timestamps_are_serialised_with_utc_offset(client):
    admin = token_for(client, *ADMIN)
    logs = client.get("/api/v1/admin/audit-logs?limit=5", headers=auth(admin)).get_json()["data"]
    assert logs and logs[0]["timestamp"].endswith("+00:00")


def test_search_with_regex_characters_does_not_error(client):
    admin = token_for(client, *ADMIN)
    for path in ("/api/v1/students?search=(", "/api/v1/expenses?period=all&search=(",
                 "/api/v1/admin/audit-logs?actor=(", "/api/v1/admin/audit-logs?limit=abc"):
        assert client.get(path, headers=auth(admin)).status_code in (200, 400), path
    assert client.get("/api/v1/students?search=(", headers=auth(admin)).status_code == 200


def test_pdf_reports_handle_markup_characters(client):
    rep = token_for(client, *REP206)
    res = client.post("/api/v1/expenses", headers=auth(rep), data={
        "expense_date": f"{get_current_billing_period()}-05", "category": "Provisions",
        "description": "Oil x<y", "amount": "100.00",  # crashed ReportLab's markup parser
    })
    assert res.status_code == 201
    expense_id = res.get_json()["data"]["expense_id"]
    assert client.get("/api/v1/reports/expenses.pdf", headers=auth(rep)).status_code == 200
    assert client.get(f"/api/v1/reports/expenses/{expense_id}/receipt.pdf", headers=auth(rep)).status_code == 200


def test_mock_email_never_fails_on_a_non_utf8_console(monkeypatch):
    import io
    import sys
    from app.notifications.service import send_email
    cp1252_console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", cp1252_console)
    assert send_email("student@gbh.local", "Test", "<p>Hello आरव, ₹ 100 due</p>") is True


def test_jwt_lifetime_follows_config():
    payload = decode_jwt_token(generate_jwt_token({"email": "someone@gbh.local"}))
    assert payload["exp"] - payload["iat"] == int(Config.JWT_EXPIRY.total_seconds())


def test_tls_options_only_for_tls_connection_strings():
    assert not _uses_tls("mongodb://localhost:27017/gbh_db")
    assert _uses_tls("mongodb+srv://user:pass@cluster0.example.mongodb.net/gbh_db")
    assert _uses_tls("mongodb://db.example.com:27017/gbh_db?tls=true")
