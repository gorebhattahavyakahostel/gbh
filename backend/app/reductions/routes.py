from datetime import datetime, timezone
from flask import Blueprint, request, g
from app.extensions import mongo
from app.config import Config
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room, roles_required
from app.common.timezone import parse_date, is_date_in_period, get_current_billing_period, calculate_inclusive_days
from app.audit.service import log_audit_event
from app.notifications.service import send_email, get_base_email_template, create_in_app_notification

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

    # Inclusive calendar days calculation
    total_days = calculate_inclusive_days(from_d, to_d)
    if total_days < Config.MIN_REDUCTION_DAYS:
        return error_response(
            f"Minimum reduction duration is {Config.MIN_REDUCTION_DAYS} continuous calendar days. "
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
    from bson import ObjectId
    try:
        obj_id = ObjectId(request_id)
    except Exception:
        return error_response("Invalid request ID format.", 400)

    req_doc = mongo.db.reductions.find_one({"_id": obj_id})
    if not req_doc:
        return error_response("Reduction request not found.", 404)

    # Data ownership check
    if user["role"] == "student" and req_doc["student_id"] != user.get("student_id"):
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
    period = request.args.get("period", get_current_billing_period())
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
        <p>Dear {req_doc['student_name']},</p>
        <p>Your reduction request from <strong>{req_doc['from_date']} to {req_doc['to_date']}</strong> ({req_doc['total_days']} days) has been <strong>{action.upper()}</strong>.</p>
        <p><strong>Remarks:</strong> {remarks or 'None'}</p>
        <p><strong>Processed by:</strong> {user['role'].replace('_', ' ').title()}</p>
        """
        send_email(student_user["email"], f"Reduction Request {action.capitalize()}", get_base_email_template(f"Reduction {action.capitalize()}", email_body))

    return success_response({"status": action}, f"Reduction request {action} successfully.")

@reductions_bp.route("/<request_id>/admin-modify", methods=["PUT"])
@jwt_required
@roles_required("admin")
def admin_modify_reduction(request_id):
    """
    Admin proposes a modification to a student reduction.
    Rather than directly forcing the change, it submits a modification proposal
    to the student with an in-app and email notification.
    The reduction is only updated when the student explicitly approves.
    """
    from bson import ObjectId
    try:
        obj_id = ObjectId(request_id)
    except Exception:
        return error_response("Invalid request ID format.", 400)

    req_doc = mongo.db.reductions.find_one({"_id": obj_id})
    if not req_doc:
        return error_response("Reduction request not found.", 404)

    data = request.get_json() or {}
    from_date_str = data.get("from_date", "").strip()
    to_date_str = data.get("to_date", "").strip()
    remarks = data.get("remarks", "").strip()

    if not from_date_str or not to_date_str or not remarks:
        return error_response("New From date, To date, and mandatory admin remarks are required.", 400)

    try:
        from_d = parse_date(from_date_str)
        to_d = parse_date(to_date_str)
    except ValueError:
        return error_response("Invalid date format. Expected YYYY-MM-DD.", 400)

    if from_d > to_d:
        return error_response("From Date must be earlier than or equal to To Date.", 400)

    proposed_days = calculate_inclusive_days(from_d, to_d)
    if proposed_days < Config.MIN_REDUCTION_DAYS:
        return error_response(f"Minimum reduction duration is {Config.MIN_REDUCTION_DAYS} continuous days.", 400)

    now_utc = datetime.now(timezone.utc)
    user = g.current_user

    proposed_mod = {
        "from_date": from_date_str,
        "to_date": to_date_str,
        "total_days": proposed_days,
        "remarks": remarks,
        "proposed_by": user["email"],
        "proposed_at": now_utc,
        "previous_values": {
            "from_date": req_doc.get("from_date"),
            "to_date": req_doc.get("to_date"),
            "total_days": req_doc.get("total_days"),
            "status": req_doc.get("status")
        }
    }

    mongo.db.reductions.update_one({"_id": obj_id}, {
        "$set": {
            "modification_status": "pending_student_approval",
            "proposed_modification": proposed_mod,
            "updated_at": now_utc
        }
    })

    # Log audit
    log_audit_event(
        actor=user["email"],
        actor_role="admin",
        action="REDUCTION_MODIFICATION_PROPOSED_BY_ADMIN",
        target_type="reduction",
        target_id=request_id,
        previous_values=proposed_mod["previous_values"],
        new_values=proposed_mod,
        remarks=remarks,
        ip_address=request.remote_addr or ""
    )

    # Notify student
    student_user = mongo.db.users.find_one({"student_id": req_doc["student_id"]})
    if student_user:
        create_in_app_notification(
            student_user["email"], "student",
            "Action Required: Reduction Modification Proposed",
            f"Admin ({user['email']}) proposed modifying your leave from {req_doc.get('from_date')} - {req_doc.get('to_date')} ({req_doc.get('total_days')} days) to {from_date_str} - {to_date_str} ({proposed_days} days). Reason: {remarks}",
            "reduction_modification",
            reduction_id=request_id,
            action_required=True,
            proposed_modification=proposed_mod
        )
        email_body = f"""
        <p>Dear {req_doc.get('student_name', 'Student')},</p>
        <p>The Hostel Administrator has proposed a modification to your mess reduction:</p>
        <ul>
          <li><strong>Current:</strong> {req_doc.get('from_date')} to {req_doc.get('to_date')} ({req_doc.get('total_days')} days)</li>
          <li><strong>Proposed:</strong> {from_date_str} to {to_date_str} ({proposed_days} days)</li>
          <li><strong>Reason:</strong> {remarks}</li>
        </ul>
        <p>Please log in to your GBH student portal to <strong>Approve</strong> or <strong>Reject</strong> this modification.</p>
        """
        send_email(student_user["email"], "Reduction Modification Requested by Admin", get_base_email_template("Reduction Modification Request", email_body))

    return success_response({
        "proposed_modification": proposed_mod,
        "modification_status": "pending_student_approval"
    }, "Modification request dispatched to student for approval.")

@reductions_bp.route("/<request_id>/modification-response", methods=["POST"])
@jwt_required
def student_modification_response(request_id):
    """
    Student approves or rejects the admin-proposed reduction modification.
    """
    from bson import ObjectId
    try:
        obj_id = ObjectId(request_id)
    except Exception:
        return error_response("Invalid request ID format.", 400)

    req_doc = mongo.db.reductions.find_one({"_id": obj_id})
    if not req_doc:
        return error_response("Reduction request not found.", 404)

    user = g.current_user
    if user["role"] == "student" and user.get("student_id") != req_doc.get("student_id"):
        return error_response("Unauthorized to respond to another student's reduction.", 403)

    if req_doc.get("modification_status") != "pending_student_approval":
        return error_response("No pending modification request found on this reduction.", 400)

    data = request.get_json() or {}
    action = data.get("action", "").lower().strip()
    student_remarks = data.get("remarks", "").strip()

    if action not in ["approve", "reject"]:
        return error_response("Action must be 'approve' or 'reject'.", 400)

    now_utc = datetime.now(timezone.utc)
    proposed = req_doc.get("proposed_modification") or {}

    if action == "approve":
        new_from = proposed.get("from_date", req_doc["from_date"])
        new_to = proposed.get("to_date", req_doc["to_date"])
        new_days = proposed.get("total_days", req_doc["total_days"])

        mongo.db.reductions.update_one({"_id": obj_id}, {
            "$set": {
                "from_date": new_from,
                "to_date": new_to,
                "total_days": new_days,
                "status": "approved",
                "modification_status": "approved_by_student",
                "student_responded_at": now_utc,
                "student_response_remarks": student_remarks,
                "updated_at": now_utc
            }
        })

        mongo.db.notifications.update_many(
            {"reduction_id": request_id},
            {"$set": {"is_read": True, "responded": True, "response": "approved"}}
        )

        log_audit_event(
            actor=user["email"],
            actor_role=user["role"],
            action="REDUCTION_MODIFICATION_APPROVED_BY_STUDENT",
            target_type="reduction",
            target_id=request_id,
            previous_values=proposed.get("previous_values", {}),
            new_values={"from_date": new_from, "to_date": new_to, "total_days": new_days},
            remarks=student_remarks,
            ip_address=request.remote_addr or ""
        )

        create_in_app_notification(
            proposed.get("proposed_by", "admin@gbh.local"), "admin",
            "Student Approved Reduction Modification",
            f"{req_doc.get('student_name')} has approved the reduction change to {new_from} - {new_to} ({new_days} days).",
            "reduction_modified"
        )

        return success_response({"status": "approved", "total_days": new_days}, "Reduction modification approved and updated.")

    else:
        # Rejected by student
        mongo.db.reductions.update_one({"_id": obj_id}, {
            "$set": {
                "modification_status": "rejected_by_student",
                "student_responded_at": now_utc,
                "student_response_remarks": student_remarks,
                "updated_at": now_utc
            }
        })

        mongo.db.notifications.update_many(
            {"reduction_id": request_id},
            {"$set": {"is_read": True, "responded": True, "response": "rejected"}}
        )

        log_audit_event(
            actor=user["email"],
            actor_role=user["role"],
            action="REDUCTION_MODIFICATION_REJECTED_BY_STUDENT",
            target_type="reduction",
            target_id=request_id,
            previous_values=proposed,
            new_values={"modification_status": "rejected_by_student"},
            remarks=student_remarks,
            ip_address=request.remote_addr or ""
        )

        create_in_app_notification(
            proposed.get("proposed_by", "admin@gbh.local"), "admin",
            "Student Declined Reduction Modification",
            f"{req_doc.get('student_name')} declined the proposed reduction modification. Remarks: {student_remarks or 'None'}",
            "reduction_declined"
        )

        return success_response({"modification_status": "rejected_by_student"}, "Reduction modification declined.")
