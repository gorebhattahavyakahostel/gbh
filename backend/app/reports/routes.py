from flask import Blueprint, request, g, send_file
from decimal import Decimal
from bson import ObjectId
from app.extensions import mongo
from app.common.response import error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room, roles_required, get_current_active_room_info
from app.common.timezone import get_current_billing_period
from app.common.decimal_util import to_decimal, format_inr
from app.reports.generator import (
    generate_student_list_pdf,
    generate_reductions_pdf,
    generate_expenses_pdf,
    generate_expense_receipt_pdf
)
from app.audit.service import log_audit_event

reports_bp = Blueprint("reports", __name__)

def get_hostel_name():
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("hostel_name"):
        return cfg["hostel_name"]
    return "Gore Bhatta Havyaka Hostel (GBH)"

@reports_bp.route("/students.pdf", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def export_students_pdf():
    """Generate and download PDF of student list."""
    students = list(mongo.db.students.find().sort("student_id", 1))
    buf = generate_student_list_pdf(students, get_hostel_name())

    log_audit_event(
        actor=g.current_user["email"],
        actor_role=g.current_user["role"],
        action="REPORT_STUDENT_LIST_EXPORTED",
        target_type="report",
        target_id="students.pdf",
        ip_address=request.remote_addr or ""
    )

    return send_file(
        buf,
        as_attachment=True,
        download_name="GBH_Student_Roster.pdf",
        mimetype="application/pdf"
    )

@reports_bp.route("/reductions.pdf", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def export_reductions_pdf():
    """Generate and download PDF of reductions for current or specified billing month."""
    period = request.args.get("period") or get_current_billing_period()
    reductions = list(mongo.db.reductions.find({"billing_period": period}).sort("submitted_at", -1))
    buf = generate_reductions_pdf(reductions, period, get_hostel_name())

    log_audit_event(
        actor=g.current_user["email"],
        actor_role=g.current_user["role"],
        action="REPORT_REDUCTIONS_EXPORTED",
        target_type="report",
        target_id=f"reductions_{period}.pdf",
        ip_address=request.remote_addr or ""
    )

    return send_file(
        buf,
        as_attachment=True,
        download_name=f"GBH_Reductions_{period}.pdf",
        mimetype="application/pdf"
    )

@reports_bp.route("/expenses.pdf", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def export_expenses_pdf():
    """
    Generate and download PDF of monthly expenses.
    Students are strictly blocked from financial expense reports.
    """
    period = request.args.get("period") or get_current_billing_period()
    user = g.current_user

    query = {"billing_period": period}
    if user["role"] == "mess_representative":
        room_number = int(user.get("assigned_room"))
        query["room_number"] = room_number
        room_label = str(room_number)
    else:
        # The Admin export covers every room; it was labelled with the active room only.
        room_number = None
        room_label = "All Rooms"

    expenses = list(mongo.db.monthly_expenses.find(query).sort("expense_date", -1))

    total_amount = Decimal("0.00")
    uploaded_bills = 0
    cat_totals = {}
    for exp in expenses:
        amt = to_decimal(exp.get("amount"))
        total_amount += amt
        cat = exp.get("category", "Other")
        cat_totals[cat] = cat_totals.get(cat, Decimal("0.00")) + amt
        if exp.get("attachment"):
            uploaded_bills += 1

    summary = {
        "total_entries": len(expenses),
        "uploaded_bills_count": uploaded_bills,
        "formatted_total_amount": format_inr(total_amount),
        "category_totals": cat_totals
    }

    buf = generate_expenses_pdf(expenses, summary, room_label, period, get_hostel_name())

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="REPORT_EXPENSES_EXPORTED",
        target_type="report",
        target_id=f"expenses_{period}.pdf",
        ip_address=request.remote_addr or ""
    )

    return send_file(
        buf,
        as_attachment=True,
        download_name=f"GBH_Expenses_{period}_Room{room_number}.pdf" if room_number else f"GBH_Expenses_{period}_AllRooms.pdf",
        mimetype="application/pdf"
    )

@reports_bp.route("/expenses/<expense_id>/receipt.pdf", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def export_expense_receipt_pdf(expense_id):
    """Generate and download individual expense payment receipt PDF voucher."""
    try:
        obj_id = ObjectId(expense_id)
        exp = mongo.db.monthly_expenses.find_one({"_id": obj_id})
    except Exception:
        exp = mongo.db.monthly_expenses.find_one({"id": expense_id})

    if not exp:
        return error_response("Expense record not found.", 404)

    user = g.current_user
    active_room = get_current_active_room_info()
    if user["role"] == "mess_representative":
        active_no = int(active_room.get("room_number")) if active_room else None
        if int(exp.get("room_number", -1)) != active_no:
            return error_response("Unauthorized: You can only generate receipts for your active mess room.", 403)

    buf = generate_expense_receipt_pdf(exp, get_hostel_name())

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="REPORT_EXPENSE_RECEIPT_EXPORTED",
        target_type="expense_receipt",
        target_id=str(expense_id),
        ip_address=request.remote_addr or ""
    )

    return send_file(
        buf,
        as_attachment=True,
        download_name=f"GBH_Receipt_{str(expense_id)[:8].upper()}.pdf",
        mimetype="application/pdf"
    )

