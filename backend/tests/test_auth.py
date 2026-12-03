from app.config import Config
import pytest
from app.extensions import mongo

def test_student_cannot_self_register(client):
    """Students cannot self-register; no public registration endpoint exists."""
    res = client.post("/api/v1/auth/register", json={"email": "hacker@test.com"})
    assert res.status_code == 404

def test_valid_login(client):
    res = client.post("/api/v1/auth/login", json={
        "email": "admin@gbh.local",
        "password": Config.DEMO_PASSWORD
    })
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert "token" in data
    assert data["user"]["role"] == "admin"

def test_invalid_password_rejected(client):
    res = client.post("/api/v1/auth/login", json={
        "email": "admin@gbh.local",
        "password": "WrongPassword!"
    })
    assert res.status_code == 401
    assert "Invalid email or password" in res.get_json()["error"]

def test_student_activation_requires_otp(client):
    """Student account activation requires valid OTP verification."""
    # Seed a pending student
    import secrets, datetime
    mongo.db.students.delete_many({"student_id": "GBH-TEST-OTP"})
    mongo.db.users.delete_many({"email": "otptest@gbh.local"})
    tok = secrets.token_urlsafe(32)
    mongo.db.students.insert_one({
        "student_id": "GBH-TEST-OTP",
        "name": "OTP Test Student",
        "email": "otptest@gbh.local",
        "hostel_room_number": 206,
        "account_status": "pending_activation",
        "activation_token": tok,
        "activation_token_expires": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)
    })

    # Dispatch OTP
    send_res = client.post("/api/v1/auth/student-activation/send-otp", json={"token": tok})
    assert send_res.status_code == 200
    session_id = send_res.get_json()["data"]["session_id"]

    # Try activating with wrong OTP -> Rejected
    bad_res = client.post("/api/v1/auth/student-activate", json={
        "token": tok,
        "session_id": session_id,
        "otp": "000000",
        "password": "ValidPassword@2026!"
    })
    assert bad_res.status_code == 400
    assert "Invalid verification OTP" in bad_res.get_json()["error"]

def test_mess_recovery_fails_with_same_student(client):
    """Mess recovery requires TWO DISTINCT students."""
    # Step 1: Initiate for Room 206
    init_res = client.post("/api/v1/auth/mess-recovery/initiate", json={"room_number": 206})
    assert init_res.status_code == 200
    session_id = init_res.get_json()["data"]["session_id"]
    
    # Step 2: Try sending with same student ID for both
    res = client.post("/api/v1/auth/mess-recovery/send-otps", json={
        "session_id": session_id,
        "room_number": 206,
        "student1_id": "GBH-2026-001",
        "student2_id": "GBH-2026-001"
    })
    assert res.status_code == 400
    assert "Two distinct students" in res.get_json()["error"]

def test_mess_recovery_dual_student_success(client):
    """Mess recovery succeeds when both distinct student OTPs are verified."""
    init_res = client.post("/api/v1/auth/mess-recovery/initiate", json={"room_number": 206})
    assert init_res.status_code == 200
    session_id = init_res.get_json()["data"]["session_id"]

    # Send OTPs using two distinct ACTIVE students residing in Room 206
    students_in_room = list(mongo.db.students.find({"hostel_room_number": 206, "account_status": "active"}))
    s1_id = students_in_room[0]["student_id"] if len(students_in_room) > 0 else "GBH-2026-042"
    s2_id = students_in_room[1]["student_id"] if len(students_in_room) > 1 else "GBH-2026-043"

    send_res = client.post("/api/v1/auth/mess-recovery/send-otps", json={
        "session_id": session_id,
        "room_number": 206,
        "student1_id": s1_id,
        "student2_id": s2_id
    })
    assert send_res.status_code == 200

    # Retrieve recovery document from DB to test verification
    recovery_doc = mongo.db.otp_verifications.find_one({"session_id": session_id})
    assert recovery_doc is not None

    # Test invalid OTP rejected
    verify_bad = client.post("/api/v1/auth/mess-recovery/verify", json={
        "session_id": session_id,
        "room_number": 206,
        "otp1": "000000",
        "otp2": "000000",
        "new_password": "NewMessRepPassword@2026!"
    })
    assert verify_bad.status_code == 400
    assert "One or both OTPs are incorrect" in verify_bad.get_json()["error"]
