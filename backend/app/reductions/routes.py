import re
from datetime import datetime, timezone, timedelta
from flask import Blueprint, request, g
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room, roles_required, get_current_active_room_info
from app.common.timezone import parse_date, is_date_in_period, get_current_billing_period, calculate_in_between_days, calculate_inclusive_days
from app.common.settings import get_min_reduction_days
from app.bills.service import frozen_months_for_absence
from app.audit.service import log_audit_event
from app.notifications.service import send_email, get_base_email_template, create_in_app_notification, esc
from app.rotations.session_service import get_current_active_session, active_session_reduction_filter

reductions_bp = Blueprint("reductions", __name__)

MAX_REDUCTION_DAYS = 31
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _prev_next_month_bounds(period_str: str):
    """Return (first_day_of_prev_month, last_day_of_next_month) for a 'YYYY-MM' period."""
    import calendar
    year, month = (int(p) for p in period_str.split("-"))
    prev_y, prev_m = (year - 1, 12) if month == 1 else (year, month - 1)
    next_y, next_m = (year + 1, 1) if month == 12 else (year, month + 1)
    from datetime import date as dt_date
    prev_start = dt_date(prev_y, prev_m, 1)
    next_end = dt_date(next_y, next_m, calendar.monthrange(next_y, next_m)[1])
    return prev_start, next_end


def _parse_and_validate_reduction_dates(from_date_str, to_date_str, period, min_days):
    """Parse strict YYYY-MM-DD dates and enforce 3-month window, period, min, and max bounds."""
    if not _ISO_DATE_RE.match(from_date_str) or not _ISO_DATE_RE.match(to_date_str):
        return None, None, 0, error_response("Invalid date format. Expected YYYY-MM-DD.", 400)

    try:
        from_d = parse_date(from_date_str)
        to_d = parse_date(to_date_str)
    except ValueError:
        return None, None, 0, error_response("Invalid calendar date. Please enter a valid date.", 400)

    if from_d >= to_d:
        return None, None, 0, error_response("From Date must be strictly earlier than To Date.", 400)

    if period:
        prev_start, next_end = _prev_next_month_bounds(period)
        if from_d < prev_start or to_d > next_end:
            return None, None, 0, error_response(
                f"Invalid date range: only previous, current, and next month dates "
                f"({prev_start.isoformat()} to {next_end.isoformat()}) are allowed.",
                400
            )
        if not is_date_in_period(from_d + timedelta(days=1), period):
            return None, None, 0, error_response(
                f"Reduction dates must start within the current calendar month ({period}): the first day away "
                "must be in this month. An absence may continue into next month.",
                400
            )

    total_days = calculate_in_between_days(from_d, to_d)
    if total_days < min_days:
        return None, None, 0, error_response(
            f"Minimum reduction duration is {min_days} continuous in-between days. "
            f"Requested duration is {total_days} days.",
            400
        )

    if total_days > MAX_REDUCTION_DAYS:
        return None, None, 0, error_response(
            f"Invalid date range: reduction duration cannot exceed {MAX_REDUCTION_DAYS} days "
            f"(requested {total_days} days).",
            400
        )

    return from_d, to_d, total_days, None


def _frozen_error(from_date_str, to_date_str):
    """Error response when an absence would change a month whose bills were already sent."""
    frozen = frozen_months_for_absence(from_date_str, to_date_str)
    if frozen:
        return error_response(
            f"Bills for {', '.join(frozen)} have already been sent to students, so absences in that month "
            "can no longer change. Ask the Admin to reopen the month first.",
            409
        )
    return None

@reductions_bp.route("/lock-status", methods=["GET"])
@jwt_required
def get_lock_status():
    """Check whether reduction submissions are currently locked by administration."""
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    is_locked = bool(cfg.get("reductions_locked", False)) if cfg else False
    return success_response({
        "is_locked": is_locked,
        "billing_period": get_current_billing_period(),
        "max_reduction_days": MAX_REDUCTION_DAYS,
    })

@reductions_bp.route("/toggle-lock", methods=["POST"])
@jwt_required
@roles_required("admin")
def toggle_reductions_lock():
    """Toggle lock state for student reduction applications (Admin only)."""
    user = g.current_user
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    current_status = bool(cfg.get("reductions_locked", False)) if cfg else False
    new_status = not current_status
    now_utc = datetime.now(timezone.utc)
    mongo.db.settings.update_one(
        {"key": "system_config"},
        {"$set": {
            "reductions_locked": new_status,
            "reductions_locked_at": now_utc,
            "reductions_locked_by": user["email"]
        }},
        upsert=True
    )
    log_audit_event(
        actor=user["email"],
        actor_role="admin",
        action="REDUCTIONS_LOCK_TOGGLED",
        target_type="system_config",
        target_id="reductions_locked",
        previous_values={"reductions_locked": current_status},
        new_values={"reductions_locked": new_status},
        remarks=f"Admin {'locked' if new_status else 'unlocked'} student reduction applications",
        ip_address=request.remote_addr or ""
    )
    msg = "Reduction applications have been locked." if new_status else "Reduction applications have been unlocked."
    return success_response({"is_locked": new_status}, msg)

@reductions_bp.route("/apply", methods=["POST"])
@jwt_required
def apply_reduction():
    """
    Student submits reduction application.
    Enforces strict business rules:
    - Admin lock status check.
    - Must belong to current calendar month in Asia/Kolkata.
    - No cross-month, past-month, or future-month dates.
    - Minimum duration: 4 continuous in-between days.
    - Overlapping/duplicate prevention.
    """
    user = g.current_user
    if user["role"] != "student":
        return error_response("Forbidden: Only students can apply for mess reduction.", 403)

    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("reductions_locked", False):
        return error_response("Reduction applications are currently locked by administration. New requests cannot be submitted.", 403)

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

    current_period = get_current_billing_period()
    min_days = get_min_reduction_days()
    from_d, to_d, total_days, date_err = _parse_and_validate_reduction_dates(
        from_date_str, to_date_str, current_period, min_days
    )
    if date_err:
        return date_err

    frozen = _frozen_error(from_date_str, to_date_str)
    if frozen:
        return frozen

    # Check for duplicate or overlapping requests for this student
    # Active requests are status in ['pending', 'approved']
    existing_requests = mongo.db.reductions.find({
        "student_id": student_id,
        "status": {"$in": ["pending", "approved"]}
    })

    for req in existing_requests:
        ex_from = parse_date(req["from_date"])
        ex_to = parse_date(req["to_date"])
        # Check date interval overlap: max(start1, start2) <= min(end1, end2)
        if max(from_d, ex_from) <= min(to_d, ex_to):
            return error_response(
                f"Date conflict: Date range ({from_date_str} to {to_date_str}) overlaps with your existing {req['status']} reduction from {req['from_date']} to {req['to_date']}. Overlapping reduction requests are not permitted.",
                400
            )

    now_utc = datetime.now(timezone.utc)
    active_room = get_current_active_room_info()
    active_sess = get_current_active_session()
    mess_room_number = int(active_room["room_number"]) if active_room and active_room.get("room_number") else None

    reduction_doc = {
        "student_id": student_id,
        "student_name": student["name"],
        "hostel_room_number": student.get("hostel_room_number"),
        "mess_room_number": mess_room_number,
        "mess_session_id": active_sess["session_id"] if active_sess else None,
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
    user = g.current_user
    period = request.args.get("period") or get_current_billing_period()
    status = request.args.get("status")
    query = {"billing_period": period}
    if status:
        query["status"] = status

    # Mess representative sees only reductions submitted for their active session
    if user.get("role") == "mess_representative":
        active_sess = get_current_active_session()
        if active_sess:
            query.update(active_session_reduction_filter(active_sess))
        else:
            assigned_room = int(user.get("assigned_room")) if user.get("assigned_room") else None
            if assigned_room:
                query["mess_room_number"] = assigned_room
    elif user.get("role") == "admin":
        room_req = request.args.get("room_number")
        if room_req:
            try:
                r_num = int(room_req)
                if r_num == 206:
                    query["$or"] = [
                        {"mess_room_number": 206},
                        {"mess_room_number": {"$exists": False}}
                    ]
                else:
                    query["mess_room_number"] = r_num
            except (ValueError, TypeError):
                pass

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

    # Check portal lock: mess representatives strictly cannot decide reductions while locked
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("reductions_locked", False) and user["role"] == "mess_representative":
        return error_response(
            "Portal is currently locked by administration. Mess room representatives cannot approve or reject reductions while locked (Read-Only mode).",
            403
        )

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

    frozen = _frozen_error(req_doc.get("from_date"), req_doc.get("to_date"))
    if frozen:
        return frozen

    # The active room manages its own billing month only; changing past months' decisions
    # would silently invalidate handover reports the Warden already approved.
    if user["role"] == "mess_representative" and req_doc.get("billing_period") != get_current_billing_period():
        return error_response("Reductions from a closed billing period can only be changed by the Admin.", 403)

    if action == "approved":
        req_from = parse_date(req_doc["from_date"])
        req_to = parse_date(req_doc["to_date"])
        conflicting = mongo.db.reductions.find({
            "_id": {"$ne": obj_id},
            "student_id": req_doc["student_id"],
            "status": "approved"
        })
        for c in conflicting:
            c_from = parse_date(c["from_date"])
            c_to = parse_date(c["to_date"])
            if max(req_from, c_from) <= min(req_to, c_to):
                return error_response(
                    f"Date conflict: Cannot approve because dates ({req_doc['from_date']} to {req_doc['to_date']}) overlap with student's already approved reduction from {c['from_date']} to {c['to_date']}.",
                    400
                )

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

    period = req_doc.get("billing_period")
    min_days = get_min_reduction_days()
    from_d, to_d, proposed_days, date_err = _parse_and_validate_reduction_dates(
        from_date_str, to_date_str, period, min_days
    )
    if date_err:
        return date_err

    for dates in ((req_doc.get("from_date"), req_doc.get("to_date")), (from_date_str, to_date_str)):
        frozen = _frozen_error(*dates)
        if frozen:
            return frozen

    # Check date overlap with any other active reduction for this student
    other_requests = mongo.db.reductions.find({
        "_id": {"$ne": obj_id},
        "student_id": req_doc["student_id"],
        "status": {"$in": ["pending", "approved"]}
    })
    for req in other_requests:
        ex_from = parse_date(req["from_date"])
        ex_to = parse_date(req["to_date"])
        if max(from_d, ex_from) <= min(to_d, ex_to):
            return error_response(
                f"Date conflict: Proposed dates ({from_date_str} to {to_date_str}) overlap with student's {req['status']} reduction from {req['from_date']} to {req['to_date']}. Overlapping reduction dates are not permitted.",
                400
            )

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
        <p>Dear {esc(req_doc.get('student_name', 'Student'))},</p>
        <p>The Hostel Administrator has proposed a modification to your mess reduction:</p>
        <ul>
          <li><strong>Current:</strong> {esc(req_doc.get('from_date'))} to {esc(req_doc.get('to_date'))} ({req_doc.get('total_days')} days)</li>
          <li><strong>Proposed:</strong> {esc(from_date_str)} to {esc(to_date_str)} ({proposed_days} days)</li>
          <li><strong>Reason:</strong> {esc(remarks)}</li>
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
    # Only the student can accept or decline: an Admin could previously "approve" their own
    # proposal on the student's behalf, defeating the consent step.
    if user["role"] != "student" or user.get("student_id") != req_doc.get("student_id"):
        return error_response("Only the student who applied can respond to a modification request.", 403)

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

        for dates in ((req_doc.get("from_date"), req_doc.get("to_date")), (new_from, new_to)):
            frozen = _frozen_error(*dates)
            if frozen:
                return frozen

        # Check overlap with any other active reduction before approving
        new_from_d = parse_date(new_from)
        new_to_d = parse_date(new_to)
        other_requests = mongo.db.reductions.find({
            "_id": {"$ne": obj_id},
            "student_id": req_doc["student_id"],
            "status": {"$in": ["pending", "approved"]}
        })
        for req in other_requests:
            ex_from = parse_date(req["from_date"])
            ex_to = parse_date(req["to_date"])
            if max(new_from_d, ex_from) <= min(new_to_d, ex_to):
                return error_response(
                    f"Cannot approve: Proposed dates ({new_from} to {new_to}) overlap with your existing {req['status']} reduction from {req['from_date']} to {req['to_date']}. Overlapping reduction requests are not permitted.",
                    400
                )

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
