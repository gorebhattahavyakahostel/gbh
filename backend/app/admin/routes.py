import re
from flask import Blueprint, request, g
from decimal import Decimal
from datetime import datetime, timezone
from bson import ObjectId
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required, get_current_active_room_info
from app.common.timezone import get_current_billing_period
from app.common.decimal_util import to_decimal, format_inr
from app.common.settings import get_min_reduction_days, get_report_window_days
from app.audit.service import log_audit_event
from app.common.validators import is_valid_email
from app.rotations.service import latest_cycle_rotation
from app.rotations.session_service import (
    build_rotation_calendar,
    enrich_session,
    ensure_active_session_exists,
    get_next_room_in_sequence,
    get_rotation_config,
    process_pending_monthly_rotation,
    active_session_reduction_filter,
)

import re
from app.common.security import hash_password, validate_strong_password
from app.config import Config

admin_bp = Blueprint("admin", __name__)

@admin_bp.route("/dashboard", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_admin_dashboard():
    """Admin Master Dashboard Aggregates."""
    process_pending_monthly_rotation()
    active_sess = ensure_active_session_exists()
    current_period = active_sess["billing_period"] if active_sess else get_current_billing_period()
    active_room = get_current_active_room_info()
    active_room_no = int(active_room["room_number"]) if active_room and active_room.get("room_number") else (active_sess.get("room_number") if active_sess else None)
    active_sess_id = active_sess.get("session_id") if active_sess else None

    total_students = mongo.db.students.count_documents({})
    active_students = mongo.db.students.count_documents({"account_status": "active"})
    total_rooms = mongo.db.rooms.count_documents({})

    active_red_query = {"billing_period": current_period}
    if active_sess_id:
        active_red_query.update(active_session_reduction_filter(active_sess))
    elif active_room_no:
        active_red_query["mess_room_number"] = active_room_no

    approved_docs = list(mongo.db.reductions.find(dict(active_red_query, status="approved")))
    approved_days = sum(r.get("total_days", 0) for r in approved_docs)
    approved_reductions = len(approved_docs)

    rejected_docs = list(mongo.db.reductions.find(dict(active_red_query, status="rejected")))
    rejected_days = sum(r.get("total_days", 0) for r in rejected_docs)
    rejected_reductions = len(rejected_docs)

    pending_docs = list(mongo.db.reductions.find(dict(active_red_query, status="pending")))
    pending_days = sum(r.get("total_days", 0) for r in pending_docs)
    pending_reductions = len(pending_docs)

    # Current session expenses ONLY (fresh session = ₹0)
    active_exp_query = {"session_id": active_sess_id} if active_sess_id else {"billing_period": current_period, "room_number": active_room_no}
    expenses = list(mongo.db.monthly_expenses.find(active_exp_query))
    expense_count = len(expenses)
    monthly_expenses_sum = sum((to_decimal(e.get("amount")) for e in expenses), Decimal("0.00"))

    # All-time / all-months institutional totals for Admin
    all_expenses = list(mongo.db.monthly_expenses.find({}))
    all_time_expenses_sum = sum((to_decimal(e.get("amount")) for e in all_expenses), Decimal("0.00"))
    all_time_expense_count = len(all_expenses)

    pending_handovers = mongo.db.handover_records.count_documents({"status": "submitted"})

    latest_rotation = latest_cycle_rotation(active_room)
    is_open = latest_rotation is not None and latest_rotation.get("status") in ("proposed", "handover_submitted")
    cfg = get_rotation_config()
    next_scheduled_room = get_next_room_in_sequence(active_room_no, cfg)
    upcoming_room = latest_rotation.get("upcoming_room") if is_open else next_scheduled_room

    recent_audits = list(mongo.db.audit_logs.find().sort("timestamp", -1).limit(8))

    return success_response({
        "total_students": total_students,
        "active_students": active_students,
        "total_rooms": total_rooms,
        "current_active_room": active_room_no,
        "upcoming_room": upcoming_room,
        "next_scheduled_room": next_scheduled_room,
        "auto_rotation_enabled": cfg["auto_rotation_enabled"],
        "rotation_alert": cfg.get("rotation_alert"),
        "active_billing_period": current_period,
        "active_session": enrich_session(active_sess) if active_sess else None,
        "sessions_calendar": build_rotation_calendar(active_sess, cfg),
        "pending_reductions": pending_reductions,
        "pending_reduction_days": pending_days,
        "approved_reductions": approved_reductions,
        "approved_reduction_days": approved_days,
        "rejected_reductions": rejected_reductions,
        "rejected_reduction_days": rejected_days,
        "monthly_expenses": float(monthly_expenses_sum),
        "formatted_monthly_expenses": format_inr(monthly_expenses_sum),
        "expense_count": expense_count,
        "all_time_monthly_expenses": float(all_time_expenses_sum),
        "formatted_all_time_expenses": format_inr(all_time_expenses_sum),
        "all_time_expense_count": all_time_expense_count,
        "pending_handovers": pending_handovers,
        "recent_activities": recent_audits
    })

@admin_bp.route("/audit-logs", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_audit_logs():
    """Retrieve filtered audit trail."""
    action = request.args.get("action")
    actor = request.args.get("actor")
    try:
        limit = min(max(int(request.args.get("limit", 50)), 1), 500)
    except (TypeError, ValueError):
        return error_response("limit must be a number.", 400)

    query = {}
    if action:
        query["action"] = action
    if actor:
        query["actor"] = {"$regex": re.escape(actor), "$options": "i"}

    logs = list(mongo.db.audit_logs.find(query).sort("timestamp", -1).limit(limit))
    return success_response(logs)

@admin_bp.route("/settings", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_settings():
    """Get configurable system settings."""
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if not cfg:
        return error_response("Settings not initialized.", 500)
    # Ensure no secrets or passwords leaked
    safe_cfg = {
        "hostel_name": cfg.get("hostel_name", "Gore Bhatta Havyaka Hostel (GBH)"),
        "institution_name": cfg.get("institution_name", ""),
        "contact_email": cfg.get("contact_email", ""),
        "contact_phone": cfg.get("contact_phone", ""),
        "min_reduction_days": get_min_reduction_days(),
        "report_window_days_before_end": get_report_window_days(),
        "expense_categories": cfg.get("expense_categories", [])
    }
    return success_response(safe_cfg)

@admin_bp.route("/settings", methods=["PUT"])
@jwt_required
@roles_required("admin")
def update_settings():
    """Update configurable system settings."""
    data = request.get_json() or {}
    updates = {}
    if "hostel_name" in data and data["hostel_name"]:
        updates["hostel_name"] = str(data["hostel_name"]).strip()
    for text_field in ("institution_name", "contact_email", "contact_phone"):
        if text_field in data:
            updates[text_field] = str(data[text_field] or "").strip()
    for int_field, label in (("min_reduction_days", "Minimum reduction days"),
                             ("report_window_days_before_end", "Report window days")):
        if int_field in data:
            try:
                value = int(data[int_field])
            except (TypeError, ValueError):
                value = 0
            if value < 1:
                return error_response(f"{label} must be a whole number of at least 1.", 400)
            updates[int_field] = value
    if "expense_categories" in data:
        if not isinstance(data["expense_categories"], list):
            return error_response("Expense categories must be a list.", 400)
        categories = [str(c).strip() for c in data["expense_categories"] if str(c).strip()]
        if not categories:
            return error_response("At least one expense category is required.", 400)
        updates["expense_categories"] = categories

    updates["updated_at"] = datetime.now(timezone.utc)
    mongo.db.settings.update_one({"key": "system_config"}, {"$set": updates}, upsert=True)

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="SYSTEM_SETTINGS_UPDATED",
        target_type="settings",
        target_id="system_config",
        new_values=updates,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "System settings updated successfully.")

@admin_bp.route("/users/<user_id>", methods=["DELETE"])
@jwt_required
@roles_required("admin")
def delete_user(user_id):
    """
    Admin permanently deletes a user account.
    Prevents self-deletion.
    Cascades to student profile if user is a student.
    Fully audited.
    """
    try:
        user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
    except Exception:
        user = mongo.db.users.find_one({"email": user_id})

    if not user:
        return error_response("User account not found.", 404)

    # Protect self-deletion
    if str(user["_id"]) == str(g.current_user["id"]) or user.get("email") == g.current_user["email"]:
        return error_response("You cannot delete your own administrator account.", 400)

    # Protect primary master administrator
    if user.get("email") == "admin@gbh.local":
        return error_response("The primary system administrator account (admin@gbh.local) is permanent and cannot be deleted.", 400)

    # Protect minimum student administrator constraint if deleting an admin
    if user.get("role") == "admin" and user.get("is_student_admin"):
        student_admin_count = mongo.db.users.count_documents({"role": "admin", "is_student_admin": True})
        if student_admin_count <= 1:
            return error_response(
                "Cannot delete administrator: At least one student administrator account must remain active in the system.",
                400
            )

    email = user.get("email", "").lower()
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "Account deleted by Administrator")

    # If student role, remove associated student record and linked admin account
    if user.get("role") == "student":
        student = mongo.db.students.find_one({"email": email})
        if student:
            s_id = student.get("student_id")
            linked_admin = mongo.db.users.find_one({
                "role": "admin",
                "is_student_admin": True,
                "$or": [{"student_id": s_id}, {"original_email": email}]
            })
            if linked_admin:
                student_admin_count = mongo.db.users.count_documents({"role": "admin", "is_student_admin": True})
                if student_admin_count <= 1:
                    return error_response(
                        "Cannot delete user: This student is the only registered student administrator. At least one student administrator must remain active.",
                        400
                    )
                mongo.db.users.delete_one({"_id": linked_admin["_id"]})

            mongo.db.students.delete_one({"_id": student["_id"]})
            mongo.db.reductions.delete_many({"student_id": s_id, "status": "pending"})
            mongo.db.otp_verifications.delete_many({"student_id": s_id})

    # Delete user record
    mongo.db.users.delete_one({"_id": user["_id"]})

    # Log audit
    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="USER_DELETED_BY_ADMIN",
        target_type="user",
        target_id=str(user["_id"]),
        previous_values={
            "email": email,
            "role": user.get("role"),
            "assigned_room": user.get("assigned_room")
        },
        remarks=reason,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, f"User account '{email}' permanently deleted.")

@admin_bp.route("/email/test", methods=["POST"])
@jwt_required
@roles_required("admin")
def send_test_email():
    """Send a test email via the active email provider (Brevo/SMTP)."""
    data = request.get_json(silent=True) or {}
    recipient = (data.get("recipient") or g.current_user["email"]).strip()
    subject = data.get("subject", "GBH Mail System Verification")
    
    html_content = f"""
    <p>Hello,</p>
    <p>This is a verification email from <strong>GBH Hostel Mess Management System</strong>.</p>
    <p><strong>Provider:</strong> Brevo Transactional Mail API</p>
    <p><strong>Recipient:</strong> {recipient}</p>
    <p><strong>Sent At:</strong> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}</p>
    <p>If you are reading this email, Brevo Mail integration is working end-to-end!</p>
    """
    
    from app.notifications.service import send_email, get_base_email_template
    success = send_email(recipient, subject, get_base_email_template("Mail Verification", html_content))
    if success:
        return success_response({"recipient": recipient}, f"Test email successfully dispatched to {recipient} via Brevo.")
    return error_response("Failed to dispatch test email. Check server email logs for details.", 500)

@admin_bp.route("/email/logs", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_email_logs():
    """Get recent email delivery logs."""
    try:
        limit = min(max(int(request.args.get("limit", 20)), 1), 100)
    except (TypeError, ValueError):
        return error_response("limit must be a number.", 400)
    logs = list(mongo.db.email_logs.find({}).sort("timestamp", -1).limit(limit))
    for l in logs:
        l["_id"] = str(l["_id"])
        if "timestamp" in l and isinstance(l["timestamp"], datetime):
            l["timestamp"] = l["timestamp"].isoformat()
    return success_response({"logs": logs})

@admin_bp.route("/admins", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_admins():
    """Retrieve all administrator accounts."""
    admins = list(mongo.db.users.find({"role": "admin"}, {"password_hash": 0}).sort("created_at", -1))
    for a in admins:
        a["_id"] = str(a["_id"])
        if "created_at" in a and isinstance(a["created_at"], datetime):
            a["created_at"] = a["created_at"].isoformat()
    return success_response({"admins": admins})

@admin_bp.route("/admins", methods=["POST"])
@jwt_required
@roles_required("admin")
def add_admin():
    """
    Create a new administrator account.
    Supports creating an admin from a registered student or an external individual.
    Automatically provisions login email in the format: {cleaned_name}@gbh.admin
    Preserves original contact email for OTP notifications and password recovery.
    """
    data = request.get_json(silent=True) or {}
    source = data.get("source", "student")
    password = data.get("password", "")

    if not password:
        return error_response("Password is required.", 400)
    if "confirm_password" in data and data.get("confirm_password") != password:
        return error_response("New password and confirm password do not match.", 400)
    is_valid, _, pwd_err = validate_strong_password(password)
    if not is_valid:
        return error_response(pwd_err, 400)

    student = None
    if source == "student":
        student_id = data.get("student_id", "").strip()
        if not student_id:
            return error_response("Please select a student from the registered roster.", 400)
        
        # Search student by student_id or _id
        try:
            student = mongo.db.students.find_one({"$or": [{"student_id": student_id}, {"_id": ObjectId(student_id)}]})
        except Exception:
            student = mongo.db.students.find_one({"student_id": student_id})
        
        if not student:
            return error_response("Selected student was not found in the roster.", 404)

        name = student.get("name", "").strip()
        original_email = student.get("email", "").strip().lower()
        phone = student.get("mobile", "").strip()
        cleaned_name = re.sub(r"[^a-zA-Z0-9]", "", name).lower()
        login_email = f"{cleaned_name}@gbh.admin"
    elif source == "other":
        name = data.get("name", "").strip()
        original_email = data.get("email", "").strip().lower()
        phone = data.get("phone", "").strip()
        if not name or not original_email:
            return error_response("Full Name and Contact Email are required for external administrators.", 400)
        if not is_valid_email(original_email):
            return error_response("Invalid contact email address.", 400)
        
        cleaned_name = re.sub(r"[^a-zA-Z0-9]", "", name).lower()
        custom_login = data.get("login_email", "").strip().lower()
        if custom_login and "@" in custom_login:
            login_email = custom_login
        else:
            login_email = f"{cleaned_name}@gbh.admin"
    else:
        return error_response("Invalid source type. Must be 'student' or 'other'.", 400)

    # Names without any Latin letters/digits (e.g. written in Kannada) produced "@gbh.admin"
    if login_email.startswith("@") or not is_valid_email(login_email):
        return error_response("Could not derive a login ID from this name. Please provide a custom login email.", 400)

    # Check if this admin login email already exists
    existing = mongo.db.users.find_one({"email": login_email})
    if existing:
        return error_response(f"An administrator account with login ID '{login_email}' already exists.", 409)

    now_utc = datetime.now(timezone.utc)
    new_admin_doc = {
        "email": login_email,
        "original_email": original_email,
        "phone": phone,
        "name": name,
        "role": "admin",
        "password_hash": hash_password(password),
        "is_active": True,
        "email_verified": True,
        "is_student_admin": (source == "student"),
        "student_id": student.get("student_id") if student else None,
        "created_at": now_utc,
        "updated_at": now_utc
    }
    insert_res = mongo.db.users.insert_one(new_admin_doc)

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ADMIN_ACCOUNT_CREATED",
        target_type="user",
        target_id=str(insert_res.inserted_id),
        new_values={
            "login_email": login_email,
            "original_email": original_email,
            "name": name,
            "is_student_admin": (source == "student")
        },
        ip_address=request.remote_addr or ""
    )

    created_admin = {
        "_id": str(insert_res.inserted_id),
        "name": name,
        "email": login_email,
        "original_email": original_email,
        "phone": phone,
        "role": "admin",
        "is_student_admin": (source == "student"),
        "student_id": student.get("student_id") if student else None,
        "created_at": now_utc.isoformat()
    }
    return success_response(created_admin, f"Administrator account successfully created with login ID '{login_email}'.")

@admin_bp.route("/admins/<admin_id>", methods=["DELETE"])
@jwt_required
@roles_required("admin")
def delete_admin(admin_id):
    """Delete an administrator account, protecting master admin and self-deletion."""
    try:
        user = mongo.db.users.find_one({"_id": ObjectId(admin_id), "role": "admin"})
    except Exception:
        user = mongo.db.users.find_one({"email": admin_id, "role": "admin"})

    if not user:
        return error_response("Administrator account not found.", 404)

    # Protect self-deletion
    if str(user["_id"]) == str(g.current_user["id"]) or user.get("email") == g.current_user["email"]:
        return error_response("You cannot delete your own active administrator account.", 400)

    # Protect primary master administrator
    if user.get("email") == "admin@gbh.local":
        return error_response("The primary system administrator account (admin@gbh.local) is permanent and cannot be deleted.", 400)

    # Protect minimum student administrator constraint: at least one student admin must remain
    if user.get("is_student_admin"):
        student_admin_count = mongo.db.users.count_documents({"role": "admin", "is_student_admin": True})
        if student_admin_count <= 1:
            return error_response(
                "Cannot delete administrator: At least one student administrator account must remain active in the system.",
                400
            )

    mongo.db.users.delete_one({"_id": user["_id"]})

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ADMIN_ACCOUNT_DELETED",
        target_type="user",
        target_id=str(user["_id"]),
        previous_values={"email": user.get("email"), "name": user.get("name")},
        ip_address=request.remote_addr or ""
    )

    return success_response(None, f"Administrator '{user.get('email')}' has been removed.")



