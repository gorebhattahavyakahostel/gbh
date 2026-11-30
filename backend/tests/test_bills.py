import pytest
from decimal import Decimal
from app.bills.service import is_food_category, calculate_monthly_bill_split

def test_is_food_category():
    assert is_food_category("Vegetables and coconut") is True
    assert is_food_category("Provisions") is True
    assert is_food_category("Milk") is True
    assert is_food_category("Daily dairy milk supply") is True

    assert is_food_category("Gas cylinders") is False
    assert is_food_category("Cook salary") is False
    assert is_food_category("Sweeper salary") is False
    assert is_food_category("Electricity") is False
    assert is_food_category("Paper bill") is False
    assert is_food_category("Cleaning accessories") is False
    assert is_food_category("Waste disposal") is False
    assert is_food_category("Other") is False

def test_september_worked_example_math():
    """Verify the exact mathematical figures from Page 2 & 3 of official GBH document."""
    total_food_cost = Decimal("110890.00")
    total_student_days = 1691
    total_common_cost = Decimal("86792.00")
    students_count = 73

    mpd = float(total_food_cost / Decimal(total_student_days))
    common_charge = float(total_common_cost / Decimal(students_count))

    assert round(mpd, 2) == 65.58
    assert round(common_charge, 2) == 1188.93

    # Example student: Shrikrishna Hegde (20 days present)
    food_20 = round(20 * mpd, 2) # 1311.53
    mess_bill_20 = round(food_20 + common_charge)
    assert mess_bill_20 == 2500
    assert mess_bill_20 + 1200 == 3700

    # Example student: Full month (30 days present)
    food_30 = round(30 * mpd, 2) # 1967.30
    mess_bill_30 = round(food_30 + common_charge)
    assert mess_bill_30 == 3156
    assert mess_bill_30 + 1200 == 4356

def test_october_worked_example_math():
    """Verify the exact mathematical figures from Page 3 of official GBH document."""
    total_food_cost = Decimal("133317.00")
    total_student_days = 1937
    total_common_cost = Decimal("86938.00")
    students_count = 75

    mpd = float(total_food_cost / Decimal(total_student_days))
    common_charge = float(total_common_cost / Decimal(students_count))

    assert round(mpd, 2) == 68.83
    assert round(common_charge, 2) == 1159.17

    # Example student: 26 days present
    food_26 = round(26 * mpd, 2) # 1789.58
    mess_bill_26 = round(food_26 + common_charge)
    assert mess_bill_26 == 2949
    assert mess_bill_26 + 1200 == 4149

def test_api_bill_split_and_my_bill(client, admin_token, active_rep_token):
    # 1. Admin gets split
    res_split = client.get(
        "/api/v1/bills/split?period=2026-11",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res_split.status_code == 200
    data = res_split.get_json()["data"]
    assert "summary" in data
    assert "students" in data
    assert data["summary"]["is_balanced"] is True

    # 2. Mess rep gets split
    res_rep = client.get(
        "/api/v1/bills/split?period=2026-11",
        headers={"Authorization": f"Bearer {active_rep_token}"}
    )
    assert res_rep.status_code == 200

    # 3. Export PDF
    res_pdf = client.get(
        "/api/v1/bills/export.pdf?period=2026-11",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res_pdf.status_code == 200
    assert res_pdf.headers["Content-Type"] == "application/pdf"
    assert res_pdf.data.startswith(b"%PDF")

def test_api_available_bill_periods(client, admin_token):
    res = client.get(
        "/api/v1/bills/periods",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert "periods" in data
    assert "active_period" in data
    assert isinstance(data["periods"], list)
    assert len(data["periods"]) > 0
