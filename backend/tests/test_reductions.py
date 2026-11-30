import pytest
from app.extensions import mongo
from app.common.timezone import get_current_billing_period

def test_reduction_valid_four_days_succeeds(client, student1_token):
    """Four-day reduction in current month succeeds."""
    mongo.db.reductions.delete_many({"student_id": "GBH-2026-001"})
    period = get_current_billing_period() # e.g. '2026-11'
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-10",
        "to_date": f"{period}-13",
        "reason": "Attending college symposium"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 201
    data = res.get_json()["data"]
    assert data["total_days"] == 4
    assert data["status"] == "pending"

def test_reduction_three_days_fails(client, student1_token):
    """Three-day reduction must fail."""
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-15",
        "to_date": f"{period}-17",
        "reason": "Weekend trip"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "Minimum reduction duration is 4" in res.get_json()["error"]

def test_reduction_same_day_fails(client, student1_token):
    """Single-day request fails (1 day < 4 days)."""
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-20",
        "to_date": f"{period}-20",
        "reason": "Personal day"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "Minimum reduction duration is 4" in res.get_json()["error"]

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

def test_reduction_cross_month_fails(client, student1_token):
    """Cross-month reduction is rejected."""
    period = get_current_billing_period()
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-28",
        "to_date": f"{shift_period(period, 1)}-02",
        "reason": "Cross month holidays"
    }, headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 400
    assert "current calendar month" in res.get_json()["error"]

def test_reduction_overlapping_fails(client, student1_token):
    """Overlapping reduction for same student is rejected."""
    period = get_current_billing_period()
    # The first test already created a pending reduction for 10th to 13th
    res = client.post("/api/v1/reductions/apply", json={
        "from_date": f"{period}-12",
        "to_date": f"{period}-16",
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
