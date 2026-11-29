import pytest
from app.extensions import mongo

def test_active_room_can_access_mess_portal(client, active_rep_token):
    """Room 206 is currently active and can access mess dashboard."""
    res = client.get("/api/v1/mess/dashboard", headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["current_active_room"] == 206

def test_inactive_room_cannot_login(client):
    """Inactive room 205 CANNOT log in."""
    res = client.post("/api/v1/auth/login", json={
        "email": "rep205@gbh.local",
        "password": "MessRep@205!"
    })
    assert res.status_code == 403
    assert "not currently active" in res.get_json()["error"].lower() or "inactive" in res.get_json()["error"].lower()

def test_inactive_room_cannot_access_mess_portal(client, inactive_rep_token):
    """Room 205 is inactive and MUST be blocked from mess dashboard."""
    res = client.get("/api/v1/mess/dashboard", headers={"Authorization": f"Bearer {inactive_rep_token}"})
    assert res.status_code == 403
    assert "active" in res.get_json()["error"].lower()

def test_inactive_room_cannot_request_mess_recovery(client):
    """Inactive room 205 CANNOT initiate password recovery."""
    res = client.post("/api/v1/auth/mess-recovery/initiate", json={"room_number": 205})
    assert res.status_code == 403
    assert "only permitted for the currently active mess room" in res.get_json()["error"]

def test_inactive_room_cannot_add_expense(client, inactive_rep_token):
    """Inactive room cannot add expenses."""
    res = client.post("/api/v1/expenses", data={
        "expense_date": "2026-11-15",
        "category": "Provisions",
        "description": "Unauthorized grocery",
        "amount": "1500.00"
    }, headers={"Authorization": f"Bearer {inactive_rep_token}"})
    assert res.status_code == 403
    assert "active" in res.get_json()["error"].lower()

def test_inactive_room_cannot_decide_reduction(client, inactive_rep_token):
    """Inactive room cannot approve/reject reduction."""
    res = client.post("/api/v1/reductions/507f1f77bcf86cd799439011/decision", json={
        "action": "approved"
    }, headers={"Authorization": f"Bearer {inactive_rep_token}"})
    assert res.status_code == 403
    assert "active" in res.get_json()["error"].lower()
