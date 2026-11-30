import pytest
from app.extensions import mongo
from app.common.timezone import get_current_billing_period

def test_reduction_valid_four_days_succeeds(client, student1_token):
    """Four-day in-between reduction in current month succeeds (e.g. 10th to 15th = 4 days)."""
    mongo.db.reductions.delete_many({"student_id": "GBH-2026-001"})
    period = get_current_billing_period() # e.g. '2026-11'
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-10",
        "to_date": f"{period}-15",
        "reason": "Attending college symposium"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 201
    data = res.get_json()["data"]
    assert data["total_days"] == 4
    assert data["status"] == "pending"

def test_reduction_three_days_fails(client, student1_token):
    """Three-day in-between reduction must fail (e.g. 16th to 20th = 3 days)."""
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-16",
        "to_date": f"{period}-20",
        "reason": "Weekend trip"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "Minimum reduction duration is 4" in res.get_json()["error"]

def test_reduction_same_day_fails(client, student1_token):
    """Single-day request fails."""
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-20",
        "to_date": f"{period}-20",
        "reason": "Personal day"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "From Date must be strictly earlier than To Date" in res.get_json()["error"]

def shift_period(period, months):
    """'YYYY-MM' moved by `months` (dates in tests must not be hard-coded to one month)."""
    year, month = (int(part) for part in period.split("-"))
    index = year * 12 + (month - 1) + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"

def test_reduction_past_month_fails(client, student1_token):
    """Past month reduction is rejected."""
    previous = shift_period(get_current_billing_period(), -1)
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{previous}-10",
        "to_date": f"{previous}-15",
        "reason": "Past festival"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "current calendar month" in res.get_json()["error"]

def test_reduction_continuing_into_next_month_succeeds(client, student1_token):
    """An absence starting this month may continue into the next (each bill counts its own days)."""
    period = get_current_billing_period()
    next_p = shift_period(period, 1)
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-24",
        "to_date": f"{next_p}-04",
        "reason": "Cross month holidays"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 201, res.get_json()
    assert res.get_json()["data"]["total_days"] >= 4
    mongo.db.reductions.delete_many({"student_id": "GBH-2026-001", "reason": "Cross month holidays"})

def test_reduction_started_last_month_fails(client, student1_token):
    """An absence whose first day away was last month can't be applied for now (no backdating)."""
    period = get_current_billing_period()
    previous = shift_period(period, -1)
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{previous}-20",
        "to_date": f"{period}-05",
        "reason": "Backdated holidays"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "current calendar month" in res.get_json()["error"]

def test_reduction_overlapping_fails(client, student1_token):
    """Overlapping reduction for same student is rejected."""
    period = get_current_billing_period()
    # The first test already created a pending reduction for 10th to 15th
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-12",
        "to_date": f"{period}-18",
        "reason": "Conflicting overlap"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "Date conflict" in res.get_json()["error"]

def test_student_cannot_approve_request(client, student1_token):
    """Students cannot approve their own reduction request."""
    res = client.post("/api/v1/reductions/507f1f77bcf86cd799439011/decision", json={
        "action": "approved"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 403

def test_reductions_lock_prevents_applications(client, admin_token, student1_token):
    """When reductions are locked by admin, students cannot apply."""
    # Admin locks reductions
    lock_res = client.post("/api/v1/reductions/toggle-lock", headers={"Authorization": f"Bearer {admin_token}"})
    assert lock_res.status_code == 200
    assert lock_res.get_json()["data"]["is_locked"] is True

    # Student tries to apply
    period = get_current_billing_period()
    apply_res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-20",
        "to_date": f"{period}-26",
        "reason": "Test locked"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert apply_res.status_code == 403
    assert "locked by administration" in apply_res.get_json()["error"]

    # Unlock for subsequent tests
    unlock_res = client.post("/api/v1/reductions/toggle-lock", headers={"Authorization": f"Bearer {admin_token}"})
    assert unlock_res.status_code == 200
    assert unlock_res.get_json()["data"]["is_locked"] is False

def test_reductions_in_between_days_exact_calculation(client, student1_token):
    """Verify strictly in-between days calculation (22nd to 29th = 6 days, not 8)."""
    from app.common.timezone import calculate_in_between_days
    from datetime import date
    days = calculate_in_between_days(date(2026, 11, 22), date(2026, 11, 29))
    assert days == 6, f"Expected 6 in-between days, got {days}"
