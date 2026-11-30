from datetime import datetime, timezone
from flask import Blueprint, request, g
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room
from app.common.timezone import parse_date, is_date_in_period, get_current_billing_period, calculate_inclusive_days
from app.common.settings import get_min_reduction_days
from app.audit.service import log_audit_event
from app.notifications.service import send_email, get_base_email_template, create_in_app_notification, esc

reductions_bp = Blueprint("reductions", __name__)

@reductions_bp.route("/apply", methods=["POST"])
@jwt_required
def apply_reduction():
    """
    Student submits reduction application.
    Enforces strict business rules:
    - Must belong to current calendar month in Asia/Kolkata.
    - No cross-month, past-month, or future-month dates.
    - Minimum duration: 4 continuous days.
    - Overlapping/duplicate prevention.
    """
    user = g.current_user
    if user["role"] != "student":
        return error_response("Forbidden: Only students can apply for mess reduction.", 403)

    student_id = user.get("student_id")
    student = mongo.db.students.find_one({"student_id": student_id, "account_status": "active"})
    if not student:
        return error_response("Active student profile required.", 400)

    data = request.get_json() or {}
    from_date_str = data.get("from_date", "").strip()
    to_date_str = data.get("to_date", "").strip()
    reason = data.get("reason", "").strip()

    if not from_date_str or not to_date_str or not reason:
        return error_response("From date, to date, and reason are required.", 400)

    try:
        from_d = parse_date(from_date_str)
        to_d = parse_date(to_date_str)
    except ValueError:
        return error_response("Invalid date format. Expected YYYY-MM-DD.", 400)

    if from_d > to_d:
        return error_response("From Date must be earlier than or equal to To Date.", 400)

    current_period = get_current_billing_period()
    # Rule: Must belong entirely to the current calendar month
    if not is_date_in_period(from_d, current_period) or not is_date_in_period(to_d, current_period):
        return error_response(
            f"Reduction dates must belong entirely to the current calendar month ({current_period}). "
            "Past, future, or cross-month applications are not permitted.",
            400
        )

    # Inclusive calendar days calculation (minimum is the Admin setting, env value as fallback)
    total_days = calculate_inclusive_days(from_d, to_d)
    min_days = get_min_reduction_days()
    if total_days < min_days:
        return error_response(
            f"Minimum reduction duration is {min_days} continuous calendar days. "
            f"Requested duration is {total_days} days.",
            400
        )

    # Check for duplicate or overlapping requests for this student
    # Active requests are status in ['pending', 'approved']
    existing_requests = mongo.db.reductions.find({
        "student_id": student_id,
        "billing_period": current_period,
        "status": {"$in": ["pending", "approved"]}
    })

    for req in existing_requests:
        ex_from = parse_date(req["from_date"])
        ex_to = parse_date(req["to_date"])
        # Check date interval overlap: max(start1, start2) <= min(end1, end2)
        if max(from_d, ex_from) <= min(to_d, ex_to):
            return error_response(
                f"Date conflict: You already have a {req['status']} reduction from {req['from_date']} to {req['to_date']}.",
                400
            )

    now_utc = datetime.now(timezone.utc)
    reduction_doc = {
        "student_id": student_id,
        "student_name": student["name"],
        "hostel_room_number": student.get("hostel_room_number"),
        "billing_period": current_period,
        "from_date": from_date_str,
        "to_date": to_date_str,
        "total_days": total_days,
        "reason": reason,
        "status": "pending",
        "submitted_at": now_utc,
        "decided_at": None,
        "decided_by": None,
        "remarks": "",
        "created_at": now_utc,
        "updated_at": now_utc
    }
    result = mongo.db.reductions.insert_one(reduction_doc)

    log_audit_event(
        actor=user["email"],
        actor_role="student",
        action="REDUCTION_SUBMITTED",
        target_type="reduction",
        target_id=str(result.inserted_id),
        new_values={"from_date": from_date_str, "to_date": to_date_str, "days": total_days, "reason": reason},
        ip_address=request.remote_addr or ""
    )

    # Notify student
    create_in_app_notification(
        user["email"], "student",
        "Reduction Request Submitted",
        f"Your reduction request for {total_days} days ({from_date_str} to {to_date_str}) was submitted successfully.",
        "reduction"
    )

    return success_response({
        "request_id": str(result.inserted_id),
        "total_days": total_days,
        "status": "pending"
    }, "Reduction request submitted successfully.", 201)

@reductions_bp.route("/my", methods=["GET"])
@jwt_required
def get_my_reductions():
    """Student views their own reduction history. Enforces data isolation."""
    user = g.current_user
    if user["role"] != "student":
        return error_response("Forbidden: Student role required.", 403)

    student_id = user.get("student_id")
    requests_list = list(mongo.db.reductions.find({"student_id": student_id}).sort("submitted_at", -1))
    return success_response(requests_list)

@reductions_bp.route("/<request_id>/cancel", methods=["POST"])
@jwt_required
def cancel_reduction(request_id):
    """Student cancels their own pending reduction request."""
    user = g.current_user
    # Reps/Admins decide requests through /decision; this endpoint used to let them
    # cancel any student's request without remarks.
    if user["role"] != "student":
        return error_response("Forbidden: Only the student who applied can cancel a reduction request.", 403)
    from bson import ObjectId
    try:
        obj_id = ObjectId(request_id)
    except Exception:
        return error_response("Invalid request ID format.", 400)

    req_doc = mongo.db.reductions.find_one({"_id": obj_id})
    if not req_doc:
        return error_response("Reduction request not found.", 404)

    # Data ownership check
    if req_doc["student_id"] != user.get("student_id"):
        return error_response("Forbidden: You cannot cancel another student's request.", 403)

    if req_doc["status"] != "pending":
        return error_response(f"Cannot cancel a request that is already '{req_doc['status']}'.", 400)

    now_utc = datetime.now(timezone.utc)
    mongo.db.reductions.update_one({"_id": obj_id}, {
        "$set": {"status": "cancelled", "updated_at": now_utc}
    })

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="REDUCTION_CANCELLED_BY_STUDENT",
        target_type="reduction",
        target_id=request_id,
        previous_values={"status": "pending"},
        new_values={"status": "cancelled"},
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Reduction request cancelled successfully.")

@reductions_bp.route("", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def list_all_reductions():
    """
    List reductions for Active Mess Representative or Admin.
    Can filter by status, billing period, and student.
    """
    period = request.args.get("period") or get_current_billing_period()
    status = request.args.get("status")
    query = {"billing_period": period}
    if status:
        query["status"] = status

    reductions_list = list(mongo.db.reductions.find(query).sort("submitted_at", -1))
    return success_response(reductions_list)

@reductions_bp.route("/<request_id>/decision", methods=["POST"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def decide_reduction(request_id):
    """
    Approve or reject a reduction request.
    Only active Mess Representative or Admin can perform this.
    Admin overrides require mandatory remarks.
    """
    user = g.current_user
    data = request.get_json() or {}
    action = data.get("action", "").lower().strip() # "approved" or "rejected"
    remarks = data.get("remarks", "").strip()

    if action not in ["approved", "rejected"]:
        return error_response("Action must be 'approved' or 'rejected'.", 400)

    # Admin override requires mandatory remarks
    if user["role"] == "admin" and not remarks:
        return error_response("Administrative override requires mandatory remarks.", 400)

    from bson import ObjectId
    try:
        obj_id = ObjectId(request_id)
    except Exception:
        return error_response("Invalid request ID format.", 400)

    req_doc = mongo.db.reductions.find_one({"_id": obj_id})
    if not req_doc:
        return error_response("Reduction request not found.", 404)

    if req_doc["status"] not in ["pending", "approved", "rejected"]:
        return error_response(f"Cannot update reduction request with status '{req_doc['status']}'.", 400)

    # The active room manages its own billing month only; changing past months' decisions
    # would silently invalidate handover reports the Warden already approved.
    if user["role"] == "mess_representative" and req_doc.get("billing_period") != get_current_billing_period():
        return error_response("Reductions from a closed billing period can only be changed by the Admin.", 403)

    now_utc = datetime.now(timezone.utc)
    mongo.db.reductions.update_one({"_id": obj_id}, {
        "$set": {
            "status": action,
            "decided_by": user["email"],
            "decided_at": now_utc,
            "remarks": remarks,
            "updated_at": now_utc
        }
    })

    # Record decision audit
    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action=f"REDUCTION_{action.upper()}",
        target_type="reduction",
        target_id=request_id,
        previous_values={"status": req_doc["status"]},
        new_values={"status": action, "remarks": remarks},
        remarks=remarks,
        ip_address=request.remote_addr or ""
    )

    # Notify student
    student_user = mongo.db.users.find_one({"student_id": req_doc["student_id"]})
    if student_user:
        create_in_app_notification(
            student_user["email"], "student",
            f"Reduction Request {action.capitalize()}",
            f"Your reduction request for {req_doc['total_days']} days ({req_doc['from_date']} to {req_doc['to_date']}) was {action}. Remarks: {remarks or 'None'}",
            "reduction"
        )
        email_body = f"""
        <p>Dear {esc(req_doc['student_name'])},</p>
        <p>Your reduction request from <strong>{esc(req_doc['from_date'])} to {esc(req_doc['to_date'])}</strong> ({req_doc['total_days']} days) has been <strong>{action.upper()}</strong>.</p>
        <p><strong>Remarks:</strong> {esc(remarks) if remarks else 'None'}</p>
        <p><strong>Processed by:</strong> {user['role'].replace('_', ' ').title()}</p>
        """
        send_email(student_user["email"], f"Reduction Request {action.capitalize()}", get_base_email_template(f"Reduction {action.capitalize()}", email_body))

    return success_response({"status": action}, f"Reduction request {action} successfully.")
