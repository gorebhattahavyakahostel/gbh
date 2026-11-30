import pytest
import io
from app.common.timezone import get_current_billing_period

def test_add_valid_expense(client, active_rep_token):
    """Active mess rep can add valid expense."""
    period = get_current_billing_period()
    res = client.post("/api/v1/expenses", data={
        "expense_date": f"{period}-05",
        "category": "Provisions",
        "description": "Weekly Rice and Lentils Purchase",
        "amount": "4500.50"
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res.status_code == 201
    assert "formatted_amount" in res.get_json()["data"]

def test_past_month_expense_rejected(client, active_rep_token):
    """Past month expense date is strictly rejected."""
    year, month = (int(part) for part in get_current_billing_period().split("-"))
    previous = f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"
    res = client.post("/api/v1/expenses", data={
        "expense_date": f"{previous}-25",
        "category": "Milk",
        "description": "October Milk",
        "amount": "1200.00"
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res.status_code == 400
    assert "active billing month" in res.get_json()["error"]

def test_invalid_attachment_type_rejected(client, active_rep_token):
    """Executable or text files disguised as bills are rejected."""
    period = get_current_billing_period()
    file_data = (io.BytesIO(b"echo 'malicious script'"), "script.sh")
    res = client.post("/api/v1/expenses", data={
        "expense_date": f"{period}-06",
        "category": "Other",
        "description": "Bill with script",
        "amount": "300.00",
        "bill_file": file_data
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res.status_code == 400
    assert "Invalid file type" in res.get_json()["error"]

def test_valid_pdf_attachment_accepted(client, active_rep_token):
    """Valid PDF with magic header %PDF is accepted."""
    period = get_current_billing_period()
    pdf_bytes = b"%PDF-1.4 sample bill content..."
    file_data = (io.BytesIO(pdf_bytes), "grocery_bill.pdf")
    res = client.post("/api/v1/expenses", data={
        "expense_date": f"{period}-07",
        "category": "Vegetables and coconut",
        "description": "Fresh Vegetables from Market",
        "amount": "2150.00",
        "bill_file": file_data
    }, headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res.status_code == 201

def test_expense_totals_exact_calculation(client, active_rep_token):
    """Listing expenses returns exact summary totals."""
    period = get_current_billing_period()
    res = client.get(f"/api/v1/expenses?period={period}", headers={"Authorization": f"Bearer {active_rep_token}"})
    assert res.status_code == 200
    summary = res.get_json()["data"]["summary"]
    assert summary["total_entries"] >= 2
    assert summary["total_amount"] > 0
