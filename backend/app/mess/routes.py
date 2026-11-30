from flask import Blueprint, g
from decimal import Decimal
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room, get_current_active_room_info
from app.common.timezone import get_current_billing_period
from app.common.decimal_util import to_decimal, format_inr
from app.common.settings import get_report_window_days
from app.rotations.service import latest_cycle_rotation

mess_bp = Blueprint("mess", __name__)

@mess_bp.route("/dashboard", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def get_mess_dashboard():
    """
    Mess Room Representative Dashboard metrics.
    Only accessible by the currently active mess room representative or Admin.
    """
    user = g.current_user
    active_room = get_current_active_room_info()
    current_period = get_current_billing_period()
    room_number = user.get("assigned_room") or (active_room.get("room_number") if active_room else None)
    room_no_int = int(room_number) if room_number else None

    # Aggregates
    total_active_students = mongo.db.students.count_documents({"account_status": "active"})
    
    red_query = {"billing_period": current_period}
    if room_no_int:
        if room_no_int == 206:
            red_query["$or"] = [
                {"mess_room_number": 206},
                {"mess_room_number": {"$exists": False}}
            ]
        else:
            red_query["mess_room_number"] = room_no_int

    approved_docs = list(mongo.db.reductions.find(dict(red_query, status="approved")))
    approved_days = sum(r.get("total_days", 0) for r in approved_docs)
    approved_reductions = len(approved_docs)

    rejected_docs = list(mongo.db.reductions.find(dict(red_query, status="rejected")))
    rejected_days = sum(r.get("total_days", 0) for r in rejected_docs)
    rejected_reductions = len(rejected_docs)

    pending_docs = list(mongo.db.reductions.find(dict(red_query, status="pending")))
    pending_days = sum(r.get("total_days", 0) for r in pending_docs)
    pending_reductions = len(pending_docs)

    # Expenses
    exp_query = {"billing_period": current_period}
    if room_no_int:
        exp_query["room_number"] = room_no_int
    expenses = list(mongo.db.monthly_expenses.find(exp_query))
    total_expense_entries = len(expenses)
    total_monthly_expenses = sum((to_decimal(e.get("amount")) for e in expenses), Decimal("0.00"))
    uploaded_bills_count = sum(1 for e in expenses if e.get("attachment"))

    # Rotation / Handover status of the active room's current cycle (not another room's)
    latest_rotation = latest_cycle_rotation(active_room)
    is_open = latest_rotation is not None and latest_rotation.get("status") in ("proposed", "handover_submitted")
    upcoming_room = latest_rotation.get("upcoming_room") if is_open else None
    handover_status = latest_rotation.get("status") if latest_rotation else "not_initiated"

    # Recent activities
    recent_reductions = list(mongo.db.reductions.find(red_query).sort("submitted_at", -1).limit(5))
    recent_expenses = list(mongo.db.monthly_expenses.find(exp_query).sort("created_at", -1).limit(5))

    return success_response({
        "current_active_room": room_number,
        "active_billing_period": current_period,
        "room_account_status": "active",
        "total_active_students": total_active_students,
        "pending_reductions": pending_reductions,
        "pending_reduction_days": pending_days,
        "approved_reductions": approved_reductions,
        "approved_reduction_days": approved_days,
        "rejected_reductions": rejected_reductions,
        "rejected_reduction_days": rejected_days,
        "total_expense_entries": total_expense_entries,
        "total_uploaded_bills": uploaded_bills_count,
        "total_monthly_expenses": float(total_monthly_expenses),
        "formatted_total_monthly_expenses": format_inr(total_monthly_expenses),
        "upcoming_room": upcoming_room,
        "handover_status": handover_status,
        "report_window_days_before_end": get_report_window_days(),
        "recent_reductions": recent_reductions,
        "recent_expenses": recent_expenses
    })
