import pytest

def test_admin_info_endpoint(client, student1_token):
    """Test student can retrieve admin and hostel contact information."""
    res = client.get("/api/v1/feedback/admin-info", headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert "hostel_name" in data
    assert "admins" in data
    assert isinstance(data["admins"], list)
    assert len(data["admins"]) >= 1

def test_submit_and_view_feedback(client, student1_token, admin_token):
    """Test student submitting bug report / suggestion and admin viewing it."""
    # Student submit
    payload = {
        "category": "bug_report",
        "priority": "high",
        "subject": "Test Bug: November Mess Bill Calculation Discrepancy",
        "message": "The days count was showing 10 instead of 12 for the recent reduction."
    }
    submit_res = client.post("/api/v1/feedback", json=payload, headers={"Authorization": f"Bearer {student1_token}"})
    assert submit_res.status_code == 200
    report = submit_res.get_json()["data"]
    report_id = report.get("id") or report.get("_id")
    assert report_id is not None
    assert report["subject"] == payload["subject"]
    assert report["status"] == "pending"

    # Student check my feedback
    my_res = client.get("/api/v1/feedback/my", headers={"Authorization": f"Bearer {student1_token}"})
    assert my_res.status_code == 200
    my_list = my_res.get_json()["data"]
    assert any((r.get("id") or r.get("_id")) == report_id for r in my_list)

    # Admin check all feedback
    admin_res = client.get("/api/v1/feedback/admin", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_res.status_code == 200
    admin_data = admin_res.get_json()["data"]
    assert "reports" in admin_data
    assert "counts" in admin_data
    assert any((r.get("id") or r.get("_id")) == report_id for r in admin_data["reports"])

    # Admin update status and reply
    update_res = client.put(
        f"/api/v1/feedback/admin/{report_id}/status",
        json={"status": "resolved", "admin_reply": "Calculations verified and adjusted in statement."},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert update_res.status_code == 200

    # Clean up test feedback
    del_res = client.delete(f"/api/v1/feedback/admin/{report_id}", headers={"Authorization": f"Bearer {admin_token}"})
    assert del_res.status_code == 200
