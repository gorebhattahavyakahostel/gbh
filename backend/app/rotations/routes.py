from datetime import datetime, timezone
from decimal import Decimal
from flask import Blueprint, request, g
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room, roles_required, get_current_active_room_info
from app.common.timezone import get_current_billing_period
from app.common.decimal_util import to_decimal
from app.audit.service import log_audit_event
from app.notifications.service import create_in_app_notification
from app.rotations.service import current_cycle_query, latest_cycle_rotation
from app.rotations.session_service import (
    ALL_ROOM_NUMBERS,
    activate_mess_session,
    build_rotation_calendar,
    enrich_session,
    ensure_active_session_exists,
    get_current_active_session,
    get_next_room_in_sequence,
    get_rotation_config,
    process_pending_monthly_rotation,
    switch_active_room,
)

rotations_bp = Blueprint("rotations", __name__)

def _switch_active_room(new_room, now_utc, session=None):
    """Make `new_room` the single active mess room and its representative the only active mess login."""
    switch_active_room(new_room, now_utc, session=session)

@rotations_bp.route("/current-status", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_rotation_status():
    """
    Get active room, active session, rotation sequence, calendar cards,
    current rotation cycle, and handover history.
    """
    # Automatically trigger any pending calendar-month rotation if a new month has started
    process_pending_monthly_rotation()

    active_room = get_current_active_room_info()
    active_sess = ensure_active_session_exists()
    current_period = get_current_billing_period()
    cfg = get_rotation_config()
    cur_room_no = active_room.get("room_number") if active_room else (active_sess.get("room_number") if active_sess else None)
    next_room = get_next_room_in_sequence(cur_room_no, cfg)

    latest_rotation = latest_cycle_rotation(active_room)
    latest_handover = None
    if latest_rotation:
        latest_handover = mongo.db.handover_records.find_one({"rotation_id": latest_rotation["_id"]})

    history = list(mongo.db.handover_records.find().sort("created_at", -1).limit(20))
    sessions_recent = [
        enrich_session(s) for s in mongo.db.mess_sessions.find().sort("started_at", -1).limit(20)
    ]

    return success_response({
        "current_active_room": cur_room_no,
        "active_billing_period": current_period,
        "active_session": enrich_session(active_sess) if active_sess else None,
        "next_scheduled_room": next_room,
        "rotation_sequence": cfg["rotation_sequence"],
        "auto_rotation_enabled": cfg["auto_rotation_enabled"],
        "rotation_wrap_around": cfg["rotation_wrap_around"],
        "rotation_alert": cfg.get("rotation_alert"),
        "sessions_calendar": build_rotation_calendar(active_sess, cfg),
        "latest_rotation": latest_rotation,
        "latest_handover": latest_handover,
        "history": history,
        "sessions": sessions_recent,
    })

@rotations_bp.route("/propose", methods=["POST"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def propose_upcoming_room():
    """
    Current active mess representative or Admin proposes upcoming mess room.
    CRITICAL: Proposing does NOT activate the room!
    """
    user = g.current_user
    data = request.get_json() or {}
    upcoming_room_raw = data.get("upcoming_room")
    remarks = data.get("remarks", "").strip()

    if not upcoming_room_raw:
        return error_response("Upcoming room number is required.", 400)

    try:
        upcoming_room = int(upcoming_room_raw)
    except (TypeError, ValueError):
        return error_response("Invalid upcoming room number.", 400)

    active_room = get_current_active_room_info()
    if not active_room:
        return error_response("No currently active mess room found.", 400)

    current_room_no = int(active_room["room_number"])
    if upcoming_room == current_room_no:
        return error_response("Upcoming room must be different from current active room.", 400)

    # Verify target room exists among 19 valid rooms
    target_room = mongo.db.rooms.find_one({"room_number": upcoming_room})
    if not target_room:
        return error_response(f"Room {upcoming_room} does not exist in mess room registry.", 404)

    cycle = current_cycle_query(active_room)
    if mongo.db.mess_rotations.find_one({**cycle, "status": "handover_submitted"}):
        return error_response("A handover for this room is already awaiting Admin review.", 409)

    current_period = get_current_billing_period()
    # Calculate next period (rough YYYY-MM next month)
    curr_dt = datetime.strptime(current_period, "%Y-%m")
    if curr_dt.month == 12:
        next_period = f"{curr_dt.year + 1}-01"
    else:
        next_period = f"{curr_dt.year}-{curr_dt.month + 1:02d}"

    now_utc = datetime.now(timezone.utc)
    # One open proposal per cycle: a new proposal replaces the previous one
    mongo.db.mess_rotations.update_many(
        {**cycle, "status": "proposed"},
        {"$set": {"status": "superseded", "updated_at": now_utc}}
    )

    rotation_doc = {
        "previous_active_room": current_room_no,
        "upcoming_room": upcoming_room,
        "previous_billing_period": current_period,
        "new_billing_period": next_period,
        "status": "proposed",
        "proposed_by": user["email"],
        "proposed_at": now_utc,
        "remarks": remarks,
        "created_at": now_utc
    }
    result = mongo.db.mess_rotations.insert_one(rotation_doc)

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="MESS_ROOM_PROPOSED",
        target_type="mess_rotation",
        target_id=str(result.inserted_id),
        new_values={"upcoming_room": upcoming_room, "status": "proposed"},
        remarks=remarks,
        ip_address=request.remote_addr or ""
    )

    create_in_app_notification(None, "admin", "Upcoming Mess Room Proposed", f"Room {current_room_no} proposed Room {upcoming_room} for the upcoming cycle.", "rotation")

    return success_response({
        "rotation_id": str(result.inserted_id),
        "upcoming_room": upcoming_room,
        "status": "proposed"
    }, f"Room {upcoming_room} proposed as upcoming room. Pending handover and Admin approval.")

@rotations_bp.route("/handover", methods=["POST"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def submit_handover():
    """
    Submit completed handover report to Admin for review.
    Captures operational metrics: students count, reductions, expenses summary.
    """
    user = g.current_user
    active_room = get_current_active_room_info()
    if not active_room:
        return error_response("No currently active mess room found.", 400)
    current_period = get_current_billing_period()
    current_room_no = int(active_room["room_number"])

    data = request.get_json() or {}
    outstanding_issues = data.get("outstanding_issues", "").strip()
    handover_remarks = data.get("handover_remarks", "").strip()

    # Find proposed rotation of the current cycle
    cycle = current_cycle_query(active_room)
    rotation = mongo.db.mess_rotations.find_one(
        {**cycle, "status": "proposed"},
        sort=[("proposed_at", -1)]
    )
    if not rotation:
        if mongo.db.mess_rotations.find_one({**cycle, "status": "handover_submitted"}):
            return error_response("A handover has already been submitted and is awaiting Admin review.", 409)
        return error_response("Please propose an upcoming room before submitting handover.", 400)

    # Compute operational aggregates for the handover
    student_count = mongo.db.students.count_documents({"account_status": "active"})

    total_red = mongo.db.reductions.count_documents({"billing_period": current_period})
    approved_red_docs = list(mongo.db.reductions.find({"billing_period": current_period, "status": "approved"}))
    approved_days = sum(r.get("total_days", 0) for r in approved_red_docs)
    pending_red = mongo.db.reductions.count_documents({"billing_period": current_period, "status": "pending"})

    active_sess = get_current_active_session()
    if active_sess:
        expense_docs = list(mongo.db.monthly_expenses.find({"session_id": active_sess["session_id"]}))
    else:
        expense_docs = list(mongo.db.monthly_expenses.find({"billing_period": current_period, "room_number": current_room_no}))
    total_exp_entries = len(expense_docs)
    total_exp_amount = sum((to_decimal(e.get("amount")) for e in expense_docs), Decimal("0.00"))
    bills_count = sum(1 for e in expense_docs if e.get("attachment"))

    now_utc = datetime.now(timezone.utc)
    handover_doc = {
        "rotation_id": rotation["_id"],
        "previous_active_room": current_room_no,
        "upcoming_room": rotation["upcoming_room"],
        "billing_period": current_period,
        "student_count": student_count,
        "reduction_summary": {
            "total_requests": total_red,
            "approved_days": approved_days,
            "pending_count": pending_red
        },
        "expense_summary": {
            "total_entries": total_exp_entries,
            "total_amount": float(total_exp_amount),
            "bills_uploaded_count": bills_count
        },
        "outstanding_issues": outstanding_issues,
        "handover_remarks": handover_remarks,
        "submitted_by": user["email"],
        "submitted_at": now_utc,
        "reviewed_by": None,
        "reviewed_at": None,
        "status": "submitted",
        "created_at": now_utc
    }
    result = mongo.db.handover_records.insert_one(handover_doc)

    mongo.db.mess_rotations.update_one(
        {"_id": rotation["_id"]},
        {"$set": {"status": "handover_submitted", "handover_id": result.inserted_id, "updated_at": now_utc}}
    )

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="HANDOVER_SUBMITTED",
        target_type="handover_record",
        target_id=str(result.inserted_id),
        new_values={"previous_room": current_room_no, "upcoming_room": rotation["upcoming_room"]},
        ip_address=request.remote_addr or ""
    )

    create_in_app_notification(None, "admin", "Handover Form Submitted", f"Handover for Room {current_room_no} to Room {rotation['upcoming_room']} is awaiting review.", "handover")

    return success_response({
        "handover_id": str(result.inserted_id),
        "status": "submitted"
    }, "Handover submitted to Admin successfully.")

@rotations_bp.route("/handover/<handover_id>/decision", methods=["POST"])
@jwt_required
@roles_required("admin")
def decide_handover(handover_id):
    """
    Admin reviews and approves or rejects handover.
    ON APPROVAL (in one transaction where the database supports it):
    - Updates current active room to inactive.
    - Activates upcoming room.
    - Updates rotation status to approved.
    - Deactivates previous room operational access immediately.
    """
    from bson import ObjectId
    try:
        obj_id = ObjectId(handover_id)
    except Exception:
        return error_response("Invalid handover ID format.", 400)

    data = request.get_json() or {}
    decision = data.get("decision", "").strip().lower() # "approved" or "rejected"
    admin_remarks = data.get("remarks", "").strip()

    if decision not in ["approved", "rejected"]:
        return error_response("Decision must be 'approved' or 'rejected'.", 400)
    if not admin_remarks:
        return error_response("Mandatory administrative review remarks required.", 400)

    handover = mongo.db.handover_records.find_one({"_id": obj_id})
    if not handover:
        return error_response("Handover record not found.", 404)

    if handover.get("status") != "submitted":
        return error_response(f"Handover has already been {handover.get('status')}.", 400)

    now_utc = datetime.now(timezone.utc)
    admin_email = g.current_user["email"]
    prev_room = handover["previous_active_room"]
    new_room = handover["upcoming_room"]
    rotation_id = handover["rotation_id"]

    if decision == "rejected":
        mongo.db.handover_records.update_one(
            {"_id": obj_id},
            {"$set": {"status": "rejected", "reviewed_by": admin_email, "reviewed_at": now_utc, "admin_remarks": admin_remarks}}
        )
        mongo.db.mess_rotations.update_one(
            {"_id": rotation_id},
            {"$set": {"status": "rejected", "remarks": admin_remarks, "updated_at": now_utc}}
        )
        log_audit_event(
            actor=admin_email,
            actor_role="admin",
            action="HANDOVER_REJECTED",
            target_type="handover_record",
            target_id=handover_id,
            remarks=admin_remarks,
            ip_address=request.remote_addr or ""
        )
        return success_response({"status": "rejected"}, "Handover has been rejected.")

    # A handover only describes the room that submitted it. Approving one after the active
    # room changed (e.g. through a direct rotation) would activate a room from stale data.
    active_room = get_current_active_room_info()
    if not active_room or int(active_room["room_number"]) != int(prev_room):
        return error_response(
            f"This handover is outdated: Room {prev_room} is no longer the active mess room. Reject it instead.",
            409
        )

    rotation_doc = mongo.db.mess_rotations.find_one({"_id": rotation_id})
    new_period = (rotation_doc.get("new_billing_period") if rotation_doc else None) or handover.get("billing_period") or get_current_billing_period()

    def on_handover_session_tx(session, new_sess_doc, closed_sessions):
        mongo.db.handover_records.update_one(
            {"_id": obj_id},
            {"$set": {
                "status": "approved",
                "reviewed_by": admin_email,
                "reviewed_at": now_utc,
                "admin_remarks": admin_remarks,
                "new_session_id": new_sess_doc["session_id"],
            }},
            session=session
        )
        mongo.db.mess_rotations.update_one(
            {"_id": rotation_id},
            {"$set": {
                "status": "approved",
                "decided_by": admin_email,
                "decided_at": now_utc,
                "remarks": admin_remarks,
                "new_session_id": new_sess_doc["session_id"],
                "updated_at": now_utc
            }},
            session=session
        )

    new_sess_doc, _ = activate_mess_session(
        new_room=new_room,
        billing_period=new_period,
        assignment_type="handover",
        assigned_by=admin_email,
        remarks=admin_remarks,
        now_utc=now_utc,
        session_callback=on_handover_session_tx,
    )

    log_audit_event(
        actor=admin_email,
        actor_role="admin",
        action="MESS_ROOM_ROTATION_APPROVED_AND_ACTIVATED",
        target_type="room",
        target_id=str(new_room),
        previous_values={"active_room": prev_room},
        new_values={"active_room": new_room, "status": "active", "session_id": new_sess_doc["session_id"]},
        remarks=admin_remarks,
        ip_address=request.remote_addr or ""
    )

    # Notify users
    create_in_app_notification(None, "admin", "Mess Room Activated", f"Room {new_room} is now the active mess room (Session {new_sess_doc['session_id']}).", "rotation")

    return success_response({
        "status": "approved",
        "active_room": new_room,
        "deactivated_room": prev_room,
        "session_id": new_sess_doc["session_id"],
    }, f"Handover approved. Mess Room {new_room} is now active with a fresh ₹0 session. Room {prev_room} session closed and archived.")

def _execute_manual_room_assignment():
    """Shared atomic handler for admin manual room assignment and direct rotation."""
    data = request.get_json() or {}
    new_room_raw = data.get("new_room_number") or data.get("room_number")
    remarks = data.get("remarks", "").strip() or "Manual mess room assignment executed by Admin"

    if not new_room_raw:
        return error_response("Target mess room number is required.", 400)

    try:
        new_room = int(new_room_raw)
    except (TypeError, ValueError):
        return error_response("Invalid room number format.", 400)

    target_room = mongo.db.rooms.find_one({"room_number": new_room})
    if not target_room:
        return error_response(f"Room {new_room} does not exist in mess room registry.", 404)

    active_room = get_current_active_room_info()
    prev_room = int(active_room["room_number"]) if active_room else None
    active_sess = get_current_active_session()

    if prev_room and new_room == prev_room and not data.get("allow_same_room_new_session"):
        return error_response(f"Room {new_room} is already the currently active mess room.", 400)

    now_utc = datetime.now(timezone.utc)
    admin_email = g.current_user["email"]
    curr_period = get_current_billing_period()

    active_students = mongo.db.students.count_documents({"account_status": "active"})
    if active_sess:
        prev_expenses = list(mongo.db.monthly_expenses.find({"session_id": active_sess["session_id"]}))
    elif prev_room:
        prev_expenses = list(mongo.db.monthly_expenses.find({"room_number": prev_room, "billing_period": curr_period}))
    else:
        prev_expenses = []
    prev_exp_sum = sum((to_decimal(e.get("amount")) for e in prev_expenses), Decimal("0.00"))

    def on_manual_session_tx(session, new_sess_doc, closed_sessions):
        rot_res = mongo.db.mess_rotations.insert_one({
            "previous_active_room": prev_room,
            "upcoming_room": new_room,
            "previous_billing_period": curr_period,
            "new_billing_period": curr_period,
            "previous_session_id": active_sess["session_id"] if active_sess else None,
            "new_session_id": new_sess_doc["session_id"],
            "assignment_type": "manual",
            "status": "approved",
            "proposed_by": admin_email,
            "decided_by": admin_email,
            "proposed_at": now_utc,
            "decided_at": now_utc,
            "remarks": remarks,
            "is_admin_direct": True,
            "created_at": now_utc,
            "updated_at": now_utc
        }, session=session)

        mongo.db.handover_records.insert_one({
            "rotation_id": rot_res.inserted_id,
            "previous_active_room": prev_room,
            "upcoming_room": new_room,
            "billing_period": curr_period,
            "previous_session_id": active_sess["session_id"] if active_sess else None,
            "new_session_id": new_sess_doc["session_id"],
            "assignment_type": "manual",
            "student_count": active_students,
            "expense_summary": {
                "total_entries": len(prev_expenses),
                "total_amount": float(prev_exp_sum)
            },
            "status": "approved",
            "submitted_by": admin_email,
            "reviewed_by": admin_email,
            "reviewed_at": now_utc,
            "admin_remarks": remarks,
            "is_admin_direct": True,
            "created_at": now_utc
        }, session=session)

    new_sess_doc, closed_sessions = activate_mess_session(
        new_room=new_room,
        billing_period=curr_period,
        assignment_type="manual",
        assigned_by=admin_email,
        remarks=remarks,
        now_utc=now_utc,
        session_callback=on_manual_session_tx,
    )

    cfg = get_rotation_config()
    next_room = get_next_room_in_sequence(new_room, cfg)

    log_audit_event(
        actor=admin_email,
        actor_role="admin",
        action="ADMIN_MANUAL_MESS_ROOM_ASSIGNMENT",
        target_type="mess_session",
        target_id=new_sess_doc["session_id"],
        previous_values={"active_room": prev_room, "closed_session_id": active_sess["session_id"] if active_sess else None},
        new_values={"active_room": new_room, "session_id": new_sess_doc["session_id"], "assignment_type": "manual", "next_scheduled_room": next_room},
        remarks=remarks,
        ip_address=request.remote_addr or ""
    )

    create_in_app_notification(
        None,
        "admin",
        "Manual Mess Room Assignment",
        f"Room {new_room} was manually assigned by {admin_email} (New Session {new_sess_doc['session_id']}, ₹0.00). Room {prev_room} session closed to history.",
        "rotation"
    )

    return success_response({
        "active_room": new_room,
        "deactivated_room": prev_room,
        "status": "approved",
        "assignment_type": "manual",
        "new_session": enrich_session(new_sess_doc),
        "closed_session_id": active_sess["session_id"] if active_sess else None,
        "next_scheduled_room": next_room,
    }, f"Room {new_room} is now active with a fresh ₹0 session ({new_sess_doc['session_id']}). Previous Room {prev_room} records locked in history.")


@rotations_bp.route("/admin-direct-rotation", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_direct_rotation():
    """Admin directly assigns / rotates active mess room immediately."""
    return _execute_manual_room_assignment()


@rotations_bp.route("/manual-assign", methods=["POST"])
@jwt_required
@roles_required("admin")
def manual_assign_mess_room():
    """Dedicated endpoint for Admin manual mess room assignment with immediate session switch."""
    return _execute_manual_room_assignment()


@rotations_bp.route("/sequence", methods=["GET", "PUT"])
@jwt_required
@roles_required("admin")
def manage_rotation_sequence():
    """View or update the predefined automatic monthly rotation sequence."""
    if request.method == "GET":
        cfg = get_rotation_config()
        active_room = get_current_active_room_info()
        cur_no = active_room.get("room_number") if active_room else None
        return success_response({
            **cfg,
            "current_active_room": cur_no,
            "next_scheduled_room": get_next_room_in_sequence(cur_no, cfg),
        })

    data = request.get_json() or {}
    updates = {"updated_at": datetime.now(timezone.utc)}

    if "rotation_sequence" in data:
        if not isinstance(data["rotation_sequence"], list):
            return error_response("rotation_sequence must be a list of room numbers.", 400)
        valid_rooms = {int(r["room_number"]) for r in mongo.db.rooms.find({}, {"room_number": 1})}
        cleaned = []
        for item in data["rotation_sequence"]:
            try:
                rn = int(item)
            except (TypeError, ValueError):
                return error_response(f"Invalid room number '{item}' in rotation sequence.", 400)
            if valid_rooms and rn not in valid_rooms:
                return error_response(f"Room {rn} does not exist in mess room registry.", 400)
            if rn not in cleaned:
                cleaned.append(rn)
        updates["rotation_sequence"] = cleaned

    if "auto_rotation_enabled" in data:
        updates["auto_rotation_enabled"] = bool(data["auto_rotation_enabled"])
    if "rotation_wrap_around" in data:
        updates["rotation_wrap_around"] = bool(data["rotation_wrap_around"])

    mongo.db.settings.update_one(
        {"key": "system_config"},
        {"$set": updates, "$unset": {"rotation_alert": ""}},
        upsert=True
    )

    cfg = get_rotation_config()
    active_room = get_current_active_room_info()
    cur_no = active_room.get("room_number") if active_room else None
    next_room = get_next_room_in_sequence(cur_no, cfg)

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ROTATION_SEQUENCE_UPDATED",
        target_type="settings",
        target_id="rotation_sequence",
        new_values={
            "rotation_sequence": cfg["rotation_sequence"],
            "auto_rotation_enabled": cfg["auto_rotation_enabled"],
            "rotation_wrap_around": cfg["rotation_wrap_around"],
        },
        ip_address=request.remote_addr or ""
    )

    return success_response({
        **cfg,
        "next_scheduled_room": next_room,
    }, "Rotation schedule updated successfully.")


@rotations_bp.route("/trigger-auto-rotation", methods=["POST"])
@jwt_required
@roles_required("admin")
def trigger_auto_rotation():
    """Admin trigger/recovery for pending automatic monthly calendar rotation."""
    data = request.get_json(silent=True) or {}
    target_period = data.get("target_period")
    result = process_pending_monthly_rotation(reference_period=target_period, allow_retry_failed=True)
    if result.get("reason") == "no_next_room":
        return error_response(result.get("message", "No next room configured in rotation sequence."), 400)
    if result.get("reason") == "failed":
        return error_response(result.get("error", "Automatic rotation failed."), 500)
    return success_response(result, "Automatic monthly rotation check completed.")


@rotations_bp.route("/sessions", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def list_mess_sessions():
    """
    List mess room sessions (active and/or closed historical sessions).
    Supports filtering by status ('active'|'closed'|'all'), month, year, billing_period, and room_number.
    """
    user = g.current_user
    status_filter = request.args.get("status", "all").strip().lower()
    period_filter = request.args.get("period", "").strip()
    month_filter = request.args.get("month", "").strip()
    year_filter = request.args.get("year", "").strip()
    room_filter = request.args.get("room_number", "").strip()
    include_expenses = request.args.get("include_expenses", "").lower() in ("1", "true", "yes")

    query = {}
    if status_filter in ("active", "closed"):
        query["status"] = status_filter
    if period_filter and period_filter != "all":
        query["billing_period"] = period_filter
    if month_filter and month_filter != "all":
        try:
            query["month"] = int(month_filter)
        except ValueError:
            pass
    if year_filter and year_filter != "all":
        try:
            query["year"] = int(year_filter)
        except ValueError:
            pass

    if user["role"] == "mess_representative":
        query["room_number"] = int(user["assigned_room"])
    elif room_filter and room_filter != "all":
        try:
            query["room_number"] = int(room_filter)
        except ValueError:
            pass

    docs = list(mongo.db.mess_sessions.find(query).sort("started_at", -1))
    enriched = [enrich_session(d, include_expenses=include_expenses) for d in docs]

    # Available filter options
    base_scope = {"room_number": int(user["assigned_room"])} if user["role"] == "mess_representative" else {}
    all_scoped = list(mongo.db.mess_sessions.find(base_scope, {"year": 1, "month": 1, "room_number": 1, "billing_period": 1}))
    years = sorted({s["year"] for s in all_scoped if s.get("year")}, reverse=True)
    rooms = sorted({s["room_number"] for s in all_scoped if s.get("room_number")})
    periods = sorted({s["billing_period"] for s in all_scoped if s.get("billing_period")}, reverse=True)

    return success_response({
        "sessions": enriched,
        "filters": {
            "years": years,
            "rooms": rooms,
            "periods": periods,
        }
    })


@rotations_bp.route("/sessions/<session_id>", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_mess_session_detail(session_id):
    """Retrieve a single session and its itemized expense ledger."""
    sess = mongo.db.mess_sessions.find_one({"session_id": session_id})
    if not sess:
        return error_response("Mess session not found.", 404)
    user = g.current_user
    if user["role"] == "mess_representative" and int(sess["room_number"]) != int(user["assigned_room"]):
        return error_response("Forbidden: You may only view sessions for your assigned mess room.", 403)
    return success_response(enrich_session(sess, include_expenses=True))
