from flask import Blueprint, request, g, make_response
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required
from app.common.timezone import get_current_billing_period
from app.extensions import mongo
from app.bills.service import calculate_monthly_bill_split
from app.reports.generator import generate_bill_sheet_pdf

bills_bp = Blueprint("bills", __name__)

@bills_bp.route("/split", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_monthly_bill_split():
    """
    Get the complete institutional monthly bill split across all students.
    Only accessible by Admin and the active Mess Representative.
    """
    period = request.args.get("period", "").strip() or get_current_billing_period()
    data = calculate_monthly_bill_split(period)
    return success_response(data)

@bills_bp.route("/my-bill", methods=["GET"])
@jwt_required
def get_my_bill():
    """
    Get personal monthly mess and rent bill breakdown for the authenticated student
    (or any student if requested by Admin / Mess Rep).
    """
    user = g.current_user
    period = request.args.get("period", "").strip() or get_current_billing_period()
    requested_student_id = request.args.get("student_id", "").strip()

    data = calculate_monthly_bill_split(period)

    target_email = user["email"]
    target_student_id = user.get("student_id")

    # If Admin or Mess Rep asks for a specific student
    if user["role"] in ["admin", "mess_representative"] and requested_student_id:
        target_student_id = requested_student_id

    # Find the student's bill in the split list
    student_bill = None
    for s in data["students"]:
        if target_student_id and s["student_id"] == target_student_id:
            student_bill = s
            break
        elif not target_student_id and s["email"].lower() == target_email.lower():
            student_bill = s
            break

    if not student_bill:
        # Fallback if student is not found or mock period has no matching student
        return error_response(
            f"No bill record found for the requested student for period {period}.",
            404
        )

    return success_response({
        "period": period,
        "days_in_month": data["days_in_month"],
        "summary": {
            "mpd": data["summary"]["mpd"],
            "common_charge": data["summary"]["common_charge"],
            "total_student_days": data["total_student_days"],
            "student_count": data["student_count"],
            "grand_total_expenses": data["summary"]["grand_total_expenses"],
        },
        "student": student_bill,
        "payment_rules": data["payment_rules"]
    })

@bills_bp.route("/export.pdf", methods=["GET"])
@jwt_required
def export_bill_sheet_pdf():
    """
    Generate and download official PDF bill sheet.
    """
    period = request.args.get("period", "").strip() or get_current_billing_period()
    data = calculate_monthly_bill_split(period)
    
    pdf_bytes = generate_bill_sheet_pdf(data)
    
    response = make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename=GBH_Bill_Sheet_{period}.pdf"
    return response
