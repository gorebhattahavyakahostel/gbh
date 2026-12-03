from app.config import Config
import pytest
from app.extensions import mongo

def test_rotation_workflow(client, active_rep_token, admin_token):
    """Full rotation workflow: propose -> submit handover -> admin approval -> atomic activation."""
    # 1. Active Room 206 proposes Room 207
    prop_res = client.post("/api/v1/rotations/propose", json={
        "upcoming_room": 207,
        "remarks": "Proposed rotation for next cycle"
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert prop_res.status_code == 200
    assert prop_res.get_json()["data"]["status"] == "proposed"

    # CRITICAL: Verify Room 207 is NOT active yet!
    r207 = mongo.db.rooms.find_one({"room_number": 207})
    assert r207["is_current_active"] is False

    # 2. Active Room 206 submits handover
    ho_res = client.post("/api/v1/rotations/handover", json={
        "outstanding_issues": "None. Gas cylinders refilled.",
        "handover_remarks": "All accounts reconciled."
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert ho_res.status_code == 200
    handover_id = ho_res.get_json()["data"]["handover_id"]

    # CRITICAL: Verify Room 207 is STILL NOT active!
    r207_after = mongo.db.rooms.find_one({"room_number": 207})
    assert r207_after["is_current_active"] is False

    # 3. Admin reviews and approves handover
    dec_res = client.post(f"/api/v1/rotations/handover/{handover_id}/decision", json={
        "decision": "approved",
        "remarks": "Accounts verified and handover accepted by Warden."
    }, headers={"Authorization": f"Bearer {admin_token}"})
    assert dec_res.status_code == 200
    assert dec_res.get_json()["data"]["active_room"] == 207

    # 4. CRITICAL: Verify Room 207 is NOW active, and Room 206 is DEACTIVATED!
    new_active = mongo.db.rooms.find_one({"room_number": 207})
    assert new_active["is_current_active"] is True
    
    old_active = mongo.db.rooms.find_one({"room_number": 206})
    assert old_active["is_current_active"] is False

    # 5. Room 206 representative now loses operational access!
    res_lost = client.get("/api/v1/mess/dashboard", headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res_lost.status_code in [401, 403]
    assert "active" in res_lost.get_json()["error"].lower() or "inactive" in res_lost.get_json()["error"].lower()

    # 6. CRITICAL: Previous Room 206 representative CANNOT log in!
    res_login_blocked = client.post("/api/v1/auth/login", json={
        "email": "rep206@gbh.local",
        "password": Config.DEMO_PASSWORD
    })
    assert res_login_blocked.status_code == 403
    assert any(term in res_login_blocked.get_json()["error"].lower() for term in ["not currently active", "inactive", "deactivated"])

    # 7. CRITICAL: New active Room 207 CAN log in and their expenses start at ZERO!
    from app.common.security import hash_password
    mongo.db.users.update_one(
        {"email": "rep207@gbh.local"},
        {"$set": {
            "password_hash": hash_password(Config.DEMO_PASSWORD),
            "role": "mess_representative",
            "name": "Room 207 Representative",
            "assigned_room": 207,
            "is_active": True
        }},
        upsert=True
    )

    res_login_new = client.post("/api/v1/auth/login", json={
        "email": "rep207@gbh.local",
        "password": Config.DEMO_PASSWORD
    })
    assert res_login_new.status_code == 200
    token_207 = res_login_new.get_json()["data"]["token"]

    res_exp_new = client.get("/api/v1/expenses", headers={"Authorization": f"Bearer {token_207}"})
    assert res_exp_new.status_code == 200
    assert res_exp_new.get_json()["data"]["summary"]["total_amount"] == 0.0
    assert res_exp_new.get_json()["data"]["summary"]["total_entries"] == 0

    # 8. CRITICAL: Admin retains full access to all historical expenses across all months!
    res_admin_all = client.get("/api/v1/expenses?period=all", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_admin_all.status_code == 200
    assert res_admin_all.get_json()["data"]["summary"]["total_entries"] > 0
