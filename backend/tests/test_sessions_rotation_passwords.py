from app.config import Config
import json
from datetime import datetime, timezone
import pytest

from app.extensions import mongo
from app.rotations.session_service import (
    ALL_ROOM_NUMBERS,
    process_pending_monthly_rotation,
    activate_mess_session,
    get_current_active_session,
)
from app.common.security import validate_strong_password


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def isolated_rotation_state(app):
    """Ensure session/rotation tests restore active room 206 and default config afterwards."""
    orig_cfg = mongo.db.settings.find_one({"key": "system_config"})
    orig_periods = list(mongo.db.billing_periods.find({}))
    orig_sessions = list(mongo.db.mess_sessions.find({}))
    orig_locks = list(mongo.db.monthly_rotation_locks.find({}))
    yield
    # Restore system_config
    mongo.db.settings.delete_many({"key": "system_config"})
    if orig_cfg:
        mongo.db.settings.insert_one(orig_cfg)
    # Restore rooms
    mongo.db.rooms.update_many({}, {"$set": {"is_current_active": False}})
    mongo.db.rooms.update_one({"room_number": 206}, {"$set": {"is_current_active": True}})
    # Restore collections
    mongo.db.billing_periods.delete_many({})
    if orig_periods:
        mongo.db.billing_periods.insert_many(orig_periods)
    mongo.db.mess_sessions.delete_many({})
    if orig_sessions:
        mongo.db.mess_sessions.insert_many(orig_sessions)
    mongo.db.monthly_rotation_locks.delete_many({})
    if orig_locks:
        mongo.db.monthly_rotation_locks.insert_many(orig_locks)
    mongo.db.monthly_expenses.delete_many({"billing_period": {"$regex": "^2029-"}})


def test_automatic_monthly_rotation_idempotent_and_missing_room_alert(app, isolated_rotation_state):
    """
    Section 1 & Section 8:
    - Automatically activates the next room in the configured rotation sequence for a new month.
    - Prevents duplicate activation for the same calendar month (atomic lock).
    - Notifies Admin without assigning an arbitrary room if no next room is configured.
    """
    # Configure deterministic sequence [206, 207, 301]
    mongo.db.settings.update_one(
        {"key": "system_config"},
        {"$set": {
            "rotation_sequence": [206, 207, 301],
            "auto_rotation_enabled": True,
            "rotation_wrap_around": False,
        }},
        upsert=True,
    )
    # Seed an active session in 2029-05 for Room 206
    sess_may, _ = activate_mess_session(206, billing_period="2029-05", assignment_type="manual", assigned_by="admin@gbh.local")
    mongo.db.monthly_expenses.insert_one({
        "session_id": sess_may["session_id"],
        "room_number": 206,
        "billing_period": "2029-05",
        "month": 5,
        "year": 2029,
        "expense_date": "2029-05-10",
        "category": "Groceries & Grains",
        "description": "May Rice Stock",
        "amount": 1200.0,
        "added_by": "rep206@gbh.local",
        "created_at": datetime.now(timezone.utc),
    })

    # Trigger calendar rollover to 2029-06 -> should activate Room 207 with ₹0
    res1 = process_pending_monthly_rotation(reference_period="2029-06")
    assert res1["rotated"] is True
    assert len(res1["activated_sessions"]) == 1
    assert res1["active_period"] == "2029-06"

    active_june = get_current_active_session()
    assert active_june["room_number"] == 207
    assert active_june["billing_period"] == "2029-06"
    assert active_june["assignment_type"] == "automatic"
    assert mongo.db.monthly_expenses.count_documents({"session_id": active_june["session_id"]}) == 0

    # Prior session must now be permanently closed
    closed_may = mongo.db.mess_sessions.find_one({"session_id": sess_may["session_id"]})
    assert closed_may["status"] == "closed"

    # Re-running rollover for 2029-06 must be strictly idempotent (no duplicate session)
    res2 = process_pending_monthly_rotation(reference_period="2029-06")
    assert res2["rotated"] is False
    assert res2["reason"] in ("up_to_date", "already_activated", "already_locked")
    assert mongo.db.mess_sessions.count_documents({"billing_period": "2029-06", "assignment_type": "automatic"}) == 1

    # Advance to 2029-07 (207 -> 301), then 2029-08 with wrap_around=False -> no next room -> Admin notified
    res3 = process_pending_monthly_rotation(reference_period="2029-07")
    assert res3["rotated"] is True
    assert get_current_active_session()["room_number"] == 301

    res4 = process_pending_monthly_rotation(reference_period="2029-08")
    assert res4["rotated"] is False
    assert res4["reason"] == "no_next_room"
    # Active room stays 301 (no arbitrary assignment)
    assert get_current_active_session()["room_number"] == 301
    alert_notif = mongo.db.notifications.find_one({"title": {"$regex": "Configure Next Mess Room", "$options": "i"}})
    assert alert_notif is not None


def test_manual_room_assignment_updates_schedule_and_isolates_same_room_reswitch(client, admin_token, isolated_rotation_state):
    """
    Section 2, 3, & 4:
    - Admin manual room assignment immediately switches room, starts at ₹0, closes prior session,
      records assignment_type='manual', admin email, and updates next_scheduled_room.
    - Switching 206 -> 207 -> 206 creates 3 distinct sessions with strict ₹500 / ₹300 / ₹0 isolation.
    """
    # Step 0: Ensure clean sequence and start Session A on Room 206
    client.put(
        "/api/v1/rotations/sequence",
        headers=_auth(admin_token),
        json={"rotation_sequence": ALL_ROOM_NUMBERS, "auto_rotation_enabled": True, "rotation_wrap_around": True},
    )
    sess_a, _ = activate_mess_session(206, billing_period="2029-01", assignment_type="manual", assigned_by="admin@gbh.local")

    # Add ₹500 to Room 206 Session A
    r_add_a = client.post(
        "/api/v1/expenses",
        headers=_auth(admin_token),
        data={"description": "Oil Tin Session A", "category": "Provisions", "amount": "500", "expense_date": "2029-01-05"},
    )
    assert r_add_a.status_code == 201
    assert r_add_a.get_json()["data"]["session_id"] == sess_a["session_id"]

    # Manual assign -> Room 207
    r_assign_b = client.post(
        "/api/v1/rotations/manual-assign",
        headers=_auth(admin_token),
        json={"new_room_number": 207, "remarks": "Switch to Room 207 for mid-month audit"},
    )
    assert r_assign_b.status_code == 200
    b_data = r_assign_b.get_json()["data"]
    assert b_data["active_room"] == 207
    assert b_data["assignment_type"] == "manual"
    assert b_data["closed_session_id"] == sess_a["session_id"]
    sess_b_id = b_data["new_session"]["session_id"]
    assert sess_b_id != sess_a["session_id"]
    # Schedule pointer advances to the room after 207 in ALL_ROOM_NUMBERS (208)
    idx_207 = ALL_ROOM_NUMBERS.index(207)
    assert b_data["next_scheduled_room"] == ALL_ROOM_NUMBERS[(idx_207 + 1) % len(ALL_ROOM_NUMBERS)]

    # Verify Room 207 starts at ₹0
    r_curr_b = client.get("/api/v1/expenses?session_id=active", headers=_auth(admin_token))
    assert r_curr_b.status_code == 200
    assert r_curr_b.get_json()["data"]["summary"]["total_amount"] == 0.0

    # Add ₹300 to Room 207 Session B
    r_add_b = client.post(
        "/api/v1/expenses",
        headers=_auth(admin_token),
        data={"description": "Vegetables Session B", "category": "Vegetables and coconut", "amount": "300", "expense_date": "2029-01-12"},
    )
    assert r_add_b.status_code == 201

    # Switch back to Room 206 -> must create brand-new Session C with ₹0 (₹500 must NOT carry forward!)
    r_assign_c = client.post(
        "/api/v1/rotations/manual-assign",
        headers=_auth(admin_token),
        json={"new_room_number": 206, "remarks": "Return to Room 206 fresh session"},
    )
    assert r_assign_c.status_code == 200
    sess_c_id = r_assign_c.get_json()["data"]["new_session"]["session_id"]
    assert sess_c_id not in (sess_a["session_id"], sess_b_id)

    r_curr_c = client.get("/api/v1/expenses?session_id=active", headers=_auth(admin_token))
    assert r_curr_c.get_json()["data"]["summary"]["total_amount"] == 0.0

    # Verify all 3 sessions exist separately in history / sessions endpoint with exact totals
    s_a_detail = client.get(f"/api/v1/rotations/sessions/{sess_a['session_id']}", headers=_auth(admin_token)).get_json()["data"]
    s_b_detail = client.get(f"/api/v1/rotations/sessions/{sess_b_id}", headers=_auth(admin_token)).get_json()["data"]
    s_c_detail = client.get(f"/api/v1/rotations/sessions/{sess_c_id}", headers=_auth(admin_token)).get_json()["data"]
    assert s_a_detail["status"] == "closed" and s_a_detail["total_amount"] == 500.0
    assert s_b_detail["status"] == "closed" and s_b_detail["total_amount"] == 300.0 and s_b_detail["assigned_by"] == "admin@gbh.local"
    assert s_c_detail["status"] == "active" and s_c_detail["total_amount"] == 0.0


def test_closed_session_permanently_read_only_for_admin(client, admin_token, isolated_rotation_state):
    """
    Section 6:
    - Closed sessions are permanently read-only (403 on edit/delete/add even for Admin).
    - Original historical expense records remain completely intact.
    """
    sess_a, _ = activate_mess_session(206, billing_period="2029-02", assignment_type="automatic", assigned_by="system")
    r_exp = client.post(
        "/api/v1/expenses",
        headers=_auth(admin_token),
        data={"description": "Milk Supply", "category": "Milk", "amount": "750", "expense_date": "2029-02-04"},
    )
    assert r_exp.status_code == 201
    exp_id = r_exp.get_json()["data"]["expense_id"]

    # Switch to 207 so sess_a becomes permanently closed
    r_assign = client.post(
        "/api/v1/rotations/manual-assign",
        headers=_auth(admin_token),
        json={"new_room_number": 207, "remarks": "Close Feb 206 session"},
    )
    assert r_assign.status_code == 200

    # Admin attempts to edit or delete historical expense in closed session -> 403 Forbidden
    r_edit = client.put(
        f"/api/v1/expenses/{exp_id}",
        headers=_auth(admin_token),
        json={"amount": 999, "reason": "Try tampering history"},
    )
    assert r_edit.status_code == 403
    assert "permanently read-only" in r_edit.get_json()["error"].lower()

    r_del = client.delete(
        f"/api/v1/expenses/{exp_id}?reason=Try%20deleting%20history",
        headers=_auth(admin_token),
    )
    assert r_del.status_code == 403

    # Adding expense into closed session explicitly -> 403 Forbidden
    r_add_closed = client.post(
        "/api/v1/expenses",
        headers=_auth(admin_token),
        data={"session_id": sess_a["session_id"], "description": "Late Entry", "amount": "100"},
    )
    assert r_add_closed.status_code == 403

    # Original expense record must remain completely intact and accessible in closed session history
    orig_exp = mongo.db.monthly_expenses.find_one({"session_id": sess_a["session_id"]})
    assert orig_exp is not None
    assert orig_exp["description"] == "Milk Supply"

    r_hist = client.get(f"/api/v1/rotations/sessions/{sess_a['session_id']}", headers=_auth(admin_token))
    assert r_hist.status_code == 200
    assert r_hist.get_json()["data"]["is_read_only"] is True
    assert r_hist.get_json()["data"]["total_amount"] == 750.0


def test_strong_password_policy_and_authenticated_change_password(client, admin_token):
    """
    Section 9:
    - Enforces min 6 chars, uppercase, lowercase, number, and special character ('Mess@123' passes).
    - Requires New Password == Confirm New Password.
    - /auth/change-password works end-to-end and restores original password cleanly.
    """
    ok, _, _ = validate_strong_password("Mess@123")
    assert ok is True

    for weak in ("12345", "mess@123", "MESS@123", "Mess@abc", "Mess1234", "Ab@1"):
        valid, _, _ = validate_strong_password(weak)
        assert valid is False, f"{weak} should fail strong password validation"

    # Mismatch confirm_password rejected
    r_mismatch = client.post(
        "/api/v1/auth/change-password",
        headers=_auth(admin_token),
        json={
            "current_password": Config.DEMO_PASSWORD,
            "new_password": "Mess@123",
            "confirm_password": "Mess@124",
        },
    )
    assert r_mismatch.status_code == 400
    assert "do not match" in r_mismatch.get_json()["error"].lower()

    # Weak password rejected even when matching
    r_weak = client.post(
        "/api/v1/auth/change-password",
        headers=_auth(admin_token),
        json={
            "current_password": Config.DEMO_PASSWORD,
            "new_password": "weak",
            "confirm_password": "weak",
        },
    )
    assert r_weak.status_code == 400

    # Valid strong password change succeeds and returns usable fresh JWT
    r_ok = client.post(
        "/api/v1/auth/change-password",
        headers=_auth(admin_token),
        json={
            "current_password": Config.DEMO_PASSWORD,
            "new_password": "Mess@123",
            "confirm_password": "Mess@123",
        },
    )
    assert r_ok.status_code == 200
    fresh_tok = r_ok.get_json()["data"]["token"]

    # Revert back to fixture password so subsequent tests using admin_token continue cleanly
    r_revert = client.post(
        "/api/v1/auth/change-password",
        headers=_auth(fresh_tok),
        json={
            "current_password": "Mess@123",
            "new_password": Config.DEMO_PASSWORD,
            "confirm_password": Config.DEMO_PASSWORD,
        },
    )
    assert r_revert.status_code == 200
