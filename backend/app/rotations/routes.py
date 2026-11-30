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

rotations_bp = Blueprint("rotations", __name__)

def _switch_active_room(new_room, now_utc, session=None):
    """Make `new_room` the single active mess room and its representative the only active mess login."""
    mongo.db.rooms.update_many(
        {"is_current_active": True, "room_number": {"$ne": new_room}},
        {"$set": {"is_current_active": False, "status": "inactive", "deactivation_date": now_utc, "updated_at": now_utc}},
        session=session
    )
    mongo.db.rooms.update_one(
        {"room_number": new_room},
        {"$set": {
            "is_current_active": True,
            "status": "active",
            "activation_date": now_utc,
            "deactivation_date": None,
            "updated_at": now_utc
        }},
        session=session
    )
    # Deactivate all other mess representative accounts in users collection, activate new room
    mongo.db.users.update_many(
        {"role": "mess_representative", "assigned_room": {"$ne": new_room}},
        {"$set": {"is_active": False, "updated_at": now_utc}},
        session=session
    )
    mongo.db.users.update_one(
        {"role": "mess_representative", "assigned_room": new_room},
        {"$set": {"is_active": True, "updated_at": now_utc}},
        session=session
    )

@rotations_bp.route("/current-status", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_rotation_status():
    """
    Get active room, the active room's current rotation cycle, and handover history.
    Students are excluded: handover records carry room-level financial totals.
    """
    active_room = get_current_active_room_info()
    current_period = get_current_billing_period()

    # Only the active room's current cycle drives the workflow. Using the newest rotation in
    # the whole system dead-ended the UI after the first approved/rejected handover.
    latest_rotation = latest_cycle_rotation(active_room)
    latest_handover = None
    if latest_rotation:
        latest_handover = mongo.db.handover_records.find_one({"rotation_id": latest_rotation["_id"]})

    history = list(mongo.db.handover_records.find().sort("created_at", -1).limit(20))

    return success_response({
        "current_active_room": active_room.get("room_number") if active_room else None,
        "active_billing_period": current_period,
        "latest_rotation": latest_rotation,
        "latest_handover": latest_handover,
        "history": history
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

    def apply_activation(session):
        # 1. Switch the active room and mess representative access
        _switch_active_room(new_room, now_utc, session)

        # 2. Update rotation and handover status
        mongo.db.handover_records.update_one(
            {"_id": obj_id},
            {"$set": {"status": "approved", "reviewed_by": admin_email, "reviewed_at": now_utc, "admin_remarks": admin_remarks}},
            session=session
        )
        mongo.db.mess_rotations.update_one(
            {"_id": rotation_id},
            {"$set": {"status": "approved", "decided_by": admin_email, "decided_at": now_utc, "remarks": admin_remarks, "updated_at": now_utc}},
            session=session
        )

        # 3. Complete previous periods and initialize the new active billing period
        mongo.db.billing_periods.update_many(
            {"status": "active"},
            {"$set": {"status": "completed", "completed_at": now_utc, "closed_by": admin_email}},
            session=session
        )
        mongo.db.billing_periods.update_one(
            {"period": new_period},
            {"$set": {
                "active_room": new_room,
                "status": "active",
                "started_at": now_utc,
                "updated_at": now_utc
            }},
            upsert=True,
            session=session
        )

    # Previously these writes ran one by one, so a failure part-way could leave zero
    # active rooms and lock every mess representative out.
    mongo.run_in_transaction(apply_activation)

    log_audit_event(
        actor=admin_email,
        actor_role="admin",
        action="MESS_ROOM_ROTATION_APPROVED_AND_ACTIVATED",
        target_type="room",
        target_id=str(new_room),
        previous_values={"active_room": prev_room},
        new_values={"active_room": new_room, "status": "active"},
        remarks=admin_remarks,
        ip_address=request.remote_addr or ""
    )

    # Notify users
    create_in_app_notification(None, "admin", "Mess Room Activated", f"Room {new_room} is now the active mess room.", "rotation")

    return success_response({
        "status": "approved",
        "active_room": new_room,
        "deactivated_room": prev_room
    }, f"Handover approved. Mess Room {new_room} is now active. Room {prev_room} access revoked.")

@rotations_bp.route("/admin-direct-rotation", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_direct_rotation():
    """
    Admin directly executes mess room handover / rotation at any time.
    Atomically deactivates current active room and activates target room.
    Revokes previous room credentials, activates new room credentials, and records audit trail.
    """
    data = request.get_json() or {}
    new_room_raw = data.get("new_room_number")
    remarks = data.get("remarks", "").strip() or "Direct administrative mess room rotation executed by Warden"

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

    if prev_room and new_room == prev_room:
        return error_response(f"Room {new_room} is already the currently active mess room.", 400)

    now_utc = datetime.now(timezone.utc)
    admin_email = g.current_user["email"]
    curr_period = get_current_billing_period()

    # Snapshot for the handover archive record
    active_students = mongo.db.students.count_documents({"account_status": "active"})
    prev_expenses = list(mongo.db.monthly_expenses.find({"room_number": prev_room, "billing_period": curr_period})) if prev_room else []
    prev_exp_sum = sum((to_decimal(e.get("amount")) for e in prev_expenses), Decimal("0.00"))

    def apply_direct_rotation(session):
        # 1. Switch the active room and mess representative access
        _switch_active_room(new_room, now_utc, session)

        # 2. Open proposals/handovers belonged to the previous room's cycle; leaving them
        #    open let the Admin later approve a stale handover and re-activate a room.
        superseded_note = "Superseded by direct administrative rotation"
        mongo.db.mess_rotations.update_many(
            {"status": {"$in": ["proposed", "handover_submitted"]}},
            {"$set": {"status": "superseded", "remarks": superseded_note, "updated_at": now_utc}},
            session=session
        )
        mongo.db.handover_records.update_many(
            {"status": "submitted"},
            {"$set": {"status": "superseded", "reviewed_by": admin_email, "reviewed_at": now_utc, "admin_remarks": superseded_note}},
            session=session
        )

        # 3. Create rotation history record
        rot_res = mongo.db.mess_rotations.insert_one({
            "previous_active_room": prev_room,
            "upcoming_room": new_room,
            "previous_billing_period": curr_period,
            "new_billing_period": curr_period,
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

        # 4. Create handover archive record
        mongo.db.handover_records.insert_one({
            "rotation_id": rot_res.inserted_id,
            "previous_active_room": prev_room,
            "upcoming_room": new_room,
            "billing_period": curr_period,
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

        # 5. Maintain active billing period
        mongo.db.billing_periods.update_one(
            {"period": curr_period},
            {"$set": {"active_room": new_room, "status": "active", "updated_at": now_utc}},
            upsert=True,
            session=session
        )

    mongo.run_in_transaction(apply_direct_rotation)

    # 6. Audit logging
    log_audit_event(
        actor=admin_email,
        actor_role="admin",
        action="ADMIN_DIRECT_MESS_ROOM_ACTIVATION",
        target_type="room",
        target_id=str(new_room),
        previous_values={"active_room": prev_room},
        new_values={"active_room": new_room, "status": "active"},
        remarks=remarks,
        ip_address=request.remote_addr or ""
    )

    create_in_app_notification(None, "admin", "Direct Mess Rotation Executed", f"Room {new_room} was directly activated by Warden. Room {prev_room} deactivated.", "rotation")

    return success_response({
        "active_room": new_room,
        "deactivated_room": prev_room,
        "status": "approved"
    }, f"Mess room successfully rotated to Room {new_room}. Room {prev_room} operational access revoked.")
