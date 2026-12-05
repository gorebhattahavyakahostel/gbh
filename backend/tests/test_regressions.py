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

ADMIN = ("admin@gbh.local", Config.DEMO_PASSWORD)
REP206 = ("rep206@gbh.local", Config.DEMO_PASSWORD)
AARAV = ("aarav.sharma@gbh.local", Config.DEMO_PASSWORD)
ROHAN = ("rohan.verma@gbh.local", Config.DEMO_PASSWORD)
KARTHIK = ("karthik.nair@gbh.local", Config.DEMO_PASSWORD)
VIKRAM = ("vikram.patel@gbh.local", Config.DEMO_PASSWORD)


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
    add_mess_rep(207, Config.DEMO_PASSWORD)
    admin = token_for(client, *ADMIN)
    res = client.post("/api/v1/rotations/admin-direct-rotation", headers=auth(admin), json={"new_room_number": 207})
    assert res.status_code == 200

    seed_database()  # create_app() runs this on every boot
    assert mongo.db.rooms.count_documents({"is_current_active": True}) == 1
    assert mongo.db.rooms.find_one({"is_current_active": True})["room_number"] == 207
    assert login(client, "rep207@gbh.local", Config.DEMO_PASSWORD).status_code == 200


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
    # Even Admin cannot edit or delete closed historical expenses (Section 6 permanent immutability)
    res = client.put(f"/api/v1/expenses/{old_expense}", headers=auth(admin), json={"amount": "5", "reason": "fix"})
    assert res.status_code == 403
    res = client.delete(f"/api/v1/expenses/{old_expense}", headers=auth(admin), json={"reason": "fix"})
    assert res.status_code == 403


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
    add_mess_rep(207, Config.DEMO_PASSWORD)
    rep = token_for(client, *REP206)
    admin = token_for(client, *ADMIN)
    assert client.post("/api/v1/rotations/propose", headers=auth(rep), json={"upcoming_room": 207}).status_code == 200
    handover_id = client.post("/api/v1/rotations/handover", headers=auth(rep), json={}).get_json()["data"]["handover_id"]
    res = client.post(f"/api/v1/rotations/handover/{handover_id}/decision", headers=auth(admin),
                      json={"decision": "approved", "remarks": "Accounts verified"})
    assert res.status_code == 200

    rep207 = token_for(client, "rep207@gbh.local", Config.DEMO_PASSWORD)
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


# ================================================================ second review (merged features)

def _expense_doc(period, category, amount, description="Test expense", room=206):
    from app.common.decimal_util import to_decimal128
    return {
        "room_number": room, "billing_period": period, "expense_date": f"{period}-05",
        "category": category, "description": description, "amount": to_decimal128(amount),
        "history": [], "created_by": "admin@gbh.local",
    }


def test_bill_sheet_pdf_is_not_available_to_students(client):
    aarav = token_for(client, *AARAV)
    admin = token_for(client, *ADMIN)
    assert client.get("/api/v1/bills/export.pdf", headers=auth(aarav)).status_code == 403
    assert client.get("/api/v1/bills/export.pdf", headers=auth(admin)).status_code == 200


def test_bill_endpoints_reject_a_malformed_period(client):
    admin = token_for(client, *ADMIN)
    assert client.get("/api/v1/bills/split?period=abc", headers=auth(admin)).status_code == 400
    assert client.get("/api/v1/bills/export.pdf?period=2026-13", headers=auth(admin)).status_code == 400


def test_mess_bill_rounds_half_rupees_up():
    from app.bills.service import calculate_monthly_bill_split
    student_count = mongo.db.students.count_documents({"account_status": {"$ne": "inactive"}})
    # A common cost giving every student exactly Rs X.50 (Python's round() rounded 2.50 down to 2)
    mongo.db.monthly_expenses.insert_one(_expense_doc("2030-01", "Electricity", f"{2.5 * student_count:.2f}"))
    split = calculate_monthly_bill_split("2030-01")
    assert split["students"] and all(s["mess_bill"] == 3 for s in split["students"])


def test_new_student_rent_defaults_to_the_room_rent(client):
    admin = token_for(client, *ADMIN)
    for room, email, mobile, expected in ((301, "rent301@gbh.local", "9876500031", 2000), (102, "rent102@gbh.local", "9876500032", 1200)):
        res = client.post("/api/v1/students", headers=auth(admin), json={
            "name": "Rent Check", "email": email, "mobile": mobile, "hostel_room_number": room,
        })
        assert res.status_code == 201
        assert float(str(mongo.db.students.find_one({"email": email})["monthly_rent"])) == expected


def test_room_residents_and_details_are_staff_only_and_hide_tokens(client):
    aarav = token_for(client, *AARAV)
    admin = token_for(client, *ADMIN)
    create_pending_student(client, admin, "pending206@gbh.local", "9876500033", room=206)
    for path in ("/api/v1/rooms/206/residents", "/api/v1/rooms/206/details"):
        assert client.get(path, headers=auth(aarav)).status_code == 403
    residents = client.get("/api/v1/rooms/206/residents", headers=auth(admin)).get_json()["data"]
    assert any(r["email"] == "pending206@gbh.local" for r in residents)
    assert all("activation_token" not in r for r in residents)


def test_purge_otp_is_email_only_and_bound_to_the_requesting_admin(client):
    admin = token_for(client, *ADMIN)
    session_id = client.post("/api/v1/admin/storage/purge-otp", headers=auth(admin)).get_json()["data"]["session_id"]
    feed = client.get("/api/v1/notifications", headers=auth(admin)).get_json()["data"]
    assert not any("OTP" in n["title"] or "OTP" in n["message"] for n in feed)

    plant_otp(session_id, "246810")
    mongo.db.otp_verifications.update_one({"session_id": session_id}, {"$set": {"admin_email": "someone@gbh.admin"}})
    payload = {"session_id": session_id, "otp": "246810"}
    assert client.post("/api/v1/admin/storage/schedule-purge", headers=auth(admin), json=payload).status_code == 400
    mongo.db.otp_verifications.update_one({"session_id": session_id}, {"$set": {"admin_email": ADMIN[0]}})
    assert client.post("/api/v1/admin/storage/schedule-purge", headers=auth(admin), json=payload).status_code == 200


def test_master_admin_can_schedule_purge_with_password_without_otp(client):
    admin = token_for(client, *ADMIN)

    # Wrong password is rejected
    bad = client.post("/api/v1/admin/storage/schedule-purge", headers=auth(admin), json={"password": "wrong-password"})
    assert bad.status_code == 401

    # Correct login password schedules purge directly without any OTP
    ok = client.post("/api/v1/admin/storage/schedule-purge", headers=auth(admin), json={"password": ADMIN[1]})
    assert ok.status_code == 200
    assert mongo.db.system_purge.find_one({"status": "scheduled", "requested_by": ADMIN[0]}) is not None

    # Non-master admin cannot use password-only authorization
    mongo.db.users.insert_one({
        "email": "secondary@gbh.admin",
        "name": "Secondary Admin",
        "role": "admin",
        "password_hash": hash_password(Config.DEMO_PASSWORD),
        "is_active": True,
        "must_change_password": False,
    })
    secondary = token_for(client, "secondary@gbh.admin", Config.DEMO_PASSWORD)
    forbidden = client.post("/api/v1/admin/storage/schedule-purge", headers=auth(secondary), json={"password": Config.DEMO_PASSWORD})
    assert forbidden.status_code == 403


def test_reduction_rejects_absurd_future_and_invalid_dates(client):
    aarav = token_for(client, *AARAV)
    period = get_current_billing_period()

    # Old dates (e.g. 2022-12-12 to 2023-01-13 = 31 days) are rejected
    old_dates = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": "2022-12-12",
        "to_date": "2023-01-13",
        "reason": "Old year",
    })
    assert old_dates.status_code == 400
    assert "previous, current, and next month" in old_dates.get_json()["error"].lower()

    # Duration exceeding 31 days within the 3-month window is rejected
    next_y, next_m = (int(period[:4]) + 1, 1) if period.endswith("-12") else (int(period[:4]), int(period[5:]) + 1)
    over_max = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-01",
        "to_date": f"{next_y:04d}-{next_m:02d}-20",
        "reason": "Too long",
    })
    assert over_max.status_code == 400
    assert "31 days" in over_max.get_json()["error"]

    # Far-future typo year (e.g. 2222-12-08 -> 71,591 days) is rejected
    far_future = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-03",
        "to_date": "2222-12-08",
        "reason": "Typo year",
    })
    assert far_future.status_code == 400
    assert "previous, current, and next month" in far_future.get_json()["error"].lower()

    # Non-existent calendar date or malformed year is rejected
    bad_cal = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-03",
        "to_date": "2026-02-30",
        "reason": "Invalid calendar date",
    })
    assert bad_cal.status_code == 400

    bad_year = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-03",
        "to_date": "20261-01-01",
        "reason": "5-digit year",
    })
    assert bad_year.status_code == 400


def test_feedback_records_room_and_mobile_and_search_is_literal(client):
    aarav = token_for(client, *AARAV)
    admin = token_for(client, *ADMIN)
    res = client.post("/api/v1/feedback", headers=auth(aarav), json={"subject": "Water (cooler)", "message": "Broken"})
    assert res.status_code == 200
    report = mongo.db.feedback_reports.find_one({"email": AARAV[0]})
    assert report["room_number"] == 206 and report["phone"] == "9812345671"
    assert client.get("/api/v1/feedback/admin?search=(", headers=auth(admin)).status_code == 200


def test_only_the_student_can_accept_a_modification_inside_the_month(client):
    aarav = token_for(client, *AARAV)
    admin = token_for(client, *ADMIN)
    period = get_current_billing_period()
    year, month = (int(p) for p in period.split("-"))
    previous_period = f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"
    request_id = client.post("/api/v1/reductions/apply", headers=auth(aarav), json={
        "from_date": f"{period}-10", "to_date": f"{period}-15", "reason": "Symposium",
    }).get_json()["data"]["request_id"]

    # The absence may continue into later months, but must still start in its own month
    outside = {"from_date": f"{previous_period}-20", "to_date": f"{period}-05", "remarks": "Shift"}
    assert client.put(f"/api/v1/reductions/{request_id}/admin-modify", headers=auth(admin), json=outside).status_code == 400

    inside = {"from_date": f"{period}-16", "to_date": f"{period}-21", "remarks": "Shift"}
    assert client.put(f"/api/v1/reductions/{request_id}/admin-modify", headers=auth(admin), json=inside).status_code == 200
    response = {"action": "approve"}
    assert client.post(f"/api/v1/reductions/{request_id}/modification-response", headers=auth(admin), json=response).status_code == 403
    assert client.post(f"/api/v1/reductions/{request_id}/modification-response", headers=auth(aarav), json=response).status_code == 200


def test_storage_exports_keep_user_text_inert(client):
    import io
    import openpyxl
    admin = token_for(client, *ADMIN)
    mongo.db.monthly_expenses.insert_one(_expense_doc(get_current_billing_period(), "Other", "10.00", description='=HYPERLINK("http://x","y")'))
    mongo.db.monthly_expenses.insert_one(_expense_doc(get_current_billing_period(), "Other", "10.00", description="Oil x<y"))

    assert client.get("/api/v1/admin/storage/export.pdf", headers=auth(admin)).status_code == 200
    res = client.get("/api/v1/admin/storage/export.xlsx", headers=auth(admin))
    assert res.status_code == 200
    workbook = openpyxl.load_workbook(io.BytesIO(res.data))
    cells = [c for ws in workbook.worksheets for row in ws.iter_rows() for c in row
             if isinstance(c.value, str) and c.value.startswith("=HYPERLINK")]
    assert cells and all(c.data_type == "s" for c in cells)
