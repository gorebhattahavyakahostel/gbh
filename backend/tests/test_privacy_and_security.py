import pytest

def test_student_cannot_view_another_student_profile(client, student1_token):
    """Student 1 cannot view Student 2 profile."""
    res = client.get("/api/v1/students/GBH-2026-002", headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 403
    assert "only view your own profile" in res.get_json()["error"]

def test_student_cannot_view_student_directory(client, student1_token):
    """Students cannot access all student directory."""
    res = client.get("/api/v1/students", headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 403

def test_student_cannot_access_financial_expenses_report(client, student1_token):
    """Students cannot export or view mess expenses."""
    res = client.get("/api/v1/reports/expenses.pdf", headers={"Authorization": f"Bearer {student1_token}"})
    assert res.status_code == 403

def test_admin_can_access_student_list_and_reports(client, admin_token):
    """Admin has full authorized access to student list and reports."""
    res = client.get("/api/v1/students", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    
    pdf_res = client.get("/api/v1/reports/students.pdf", headers={"Authorization": f"Bearer {admin_token}"})
    assert pdf_res.status_code == 200
    assert pdf_res.headers.get("Content-Type") == "application/pdf"

def test_auto_generated_student_id_by_admin_and_mess_rep(client, admin_token, active_rep_token):
    """Student ID is automatically generated when Admin or active Mess Rep adds a student."""
    from app.extensions import mongo
    mongo.db.students.delete_many({"email": {"$in": ["autostudent1@gbh.local", "autostudent2@gbh.local"]}})

    # 1. Admin creates student without student_id
    res1 = client.post("/api/v1/students", json={
        "name": "Auto Student One",
        "email": "autostudent1@gbh.local",
        "mobile": "9876543211",
        "hostel_room_number": 206
    }, headers={"Authorization": f"Bearer {admin_token}"})
    assert res1.status_code == 201
    sid1 = res1.get_json()["data"]["student_id"]
    assert sid1.startswith("GBH-")

    # 2. Active Mess Representative creates student without student_id
    res2 = client.post("/api/v1/students", json={
        "name": "Auto Student Two",
        "email": "autostudent2@gbh.local",
        "mobile": "9876543212",
        "hostel_room_number": 206
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res2.status_code == 201
    sid2 = res2.get_json()["data"]["student_id"]
    assert sid2.startswith("GBH-")
    assert sid1 != sid2

    # Cleanup
    mongo.db.students.delete_many({"email": {"$in": ["autostudent1@gbh.local", "autostudent2@gbh.local"]}})

