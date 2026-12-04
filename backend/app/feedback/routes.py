import re
from flask import Blueprint, request, g
from datetime import datetime, timezone
from bson import ObjectId
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required
from app.audit.service import log_audit_event
from app.notifications.service import create_in_app_notification

feedback_bp = Blueprint("feedback", __name__)

@feedback_bp.route("/admin-info", methods=["GET"])
@jwt_required
def get_admin_info():
    """Retrieve hostel administration and warden contact details for students and residents."""
    cfg = mongo.db.settings.find_one({"key": "system_config"}) or {}
    
    admins = list(mongo.db.users.find({"role": "admin"}, {
        "_id": 1,
        "name": 1,
        "email": 1,
        "original_email": 1,
        "phone": 1,
        "is_student_admin": 1,
        "created_at": 1
    }))
    
    admin_list = []
    for a in admins:
        raw_contact = a.get("original_email") or a.get("real_email") or ""
        if not raw_contact:
            raw_login = (a.get("email") or "").strip()
            if raw_login and not raw_login.lower().endswith((".local", ".admin")):
                raw_contact = raw_login
        admin_list.append({
            "id": str(a["_id"]),
            "name": a.get("name", "Hostel Administrator"),
            "email": raw_contact or "Hostel Office Contact",
            "phone": a.get("phone") or "Hostel Office Contact",
            "role_title": "Student Administrator" if a.get("is_student_admin") else "Hostel Warden / Master Administrator",
            "is_student_admin": bool(a.get("is_student_admin"))
        })

    raw_cfg_email = (cfg.get("contact_email") or "").strip()
    if raw_cfg_email.lower().endswith((".local", ".admin")):
        raw_cfg_email = ""
    from app.config import Config
    public_contact_email = raw_cfg_email or (Config.ADMIN_EMAIL or Config.MAIL_FROM or "")

    return success_response({
        "hostel_name": cfg.get("hostel_name", "Gore Bhatta Havyaka Hostel (GBH)"),
        "institution_name": cfg.get("institution_name", "Gore Bhatta Havyaka Hostel (GBH)"),
        "contact_email": public_contact_email,
        "contact_phone": cfg.get("contact_phone", "+91 94812 34567"),
        "office_location": "GBH Administrative Office, Ground Floor",
        "office_hours": "08:30 AM - 08:00 PM (Daily)",
        "emergency_contact": "+91 94812 34567",
        "notice": "For urgent room allocation, mess reduction disputes, or payment queries, please reach out to any administrator above.",
        "admins": admin_list
    })

@feedback_bp.route("", methods=["POST"])
@jwt_required
def submit_feedback():
    """Submit a student/resident feedback, bug report, or feature suggestion."""
    user = g.current_user
    data = request.get_json() or {}

    subject = (data.get("subject") or "").strip()
    message = (data.get("message") or "").strip()
    category = (data.get("category") or "suggestion").strip().lower()
    priority = (data.get("priority") or "medium").strip().lower()

    if not subject:
        return error_response("Please provide a short summary or subject for your report.", 400)
    if not message:
        return error_response("Please provide detailed description or remarks.", 400)

    valid_categories = ["bug_report", "suggestion", "expense_issue", "general_feedback", "other"]
    if category not in valid_categories:
        category = "general_feedback"

    valid_priorities = ["low", "medium", "high", "urgent"]
    if priority not in valid_priorities:
        priority = "medium"

    # Look up linked student profile details if available
    student = None
    student_id = user.get("student_id")
    if student_id:
        student = mongo.db.students.find_one({"student_id": student_id})
    if not student:
        student = mongo.db.students.find_one({"email": user.get("email")})

    student_name = student.get("name") if student else user.get("name", "Student Resident")
    student_roll = student.get("student_id") if student else (user.get("student_id") or "N/A")
    student_room = student.get("hostel_room_number") if student else (user.get("assigned_room") or "N/A")
    student_phone = student.get("mobile") if student else (user.get("phone") or "N/A")
    student_email = user.get("email")

    now_utc = datetime.now(timezone.utc)

    report_doc = {
        "user_id": str(user["id"]),
        "user_role": user.get("role", "student"),
        "student_id": student_roll,
        "student_name": student_name,
        "room_number": student_room,
        "email": student_email,
        "phone": student_phone,
        "category": category,
        "priority": priority,
        "subject": subject,
        "message": message,
        "status": "pending",  # 'pending', 'reviewed', 'resolved'
        "admin_reply": "",
        "created_at": now_utc,
        "updated_at": now_utc
    }

    insert_result = mongo.db.feedback_reports.insert_one(report_doc)
    report_doc["_id"] = str(insert_result.inserted_id)
    report_doc["created_at"] = now_utc.isoformat()
    report_doc["updated_at"] = now_utc.isoformat()

    # Dispatch in-app notification to all active administrators
    try:
        admins = list(mongo.db.users.find({"role": "admin"}))
        for adm in admins:
            create_in_app_notification(
                recipient_email=adm.get("email"),
                recipient_role="admin",
                title=f"New Student {category.replace('_', ' ').title()}: {subject[:35]}",
                message=f"Student {student_name} (Room {student_room}, Roll {student_roll}) reported: {message[:100]}...",
                category="feedback"
            )
    except Exception as e:
        print(f"[FEEDBACK] Notification dispatch error: {e}")

    log_audit_event(
        actor=user.get("email"),
        actor_role=user.get("role"),
        action="FEEDBACK_REPORT_SUBMITTED",
        target_type="feedback",
        target_id=str(insert_result.inserted_id),
        new_values={
            "category": category,
            "subject": subject,
            "student_name": student_name,
            "room_number": student_room
        },
        ip_address=request.remote_addr or ""
    )

    return success_response(
        report_doc,
        "Thank you! Your feedback/report has been submitted and delivered to the hostel administration."
    )

@feedback_bp.route("/my", methods=["GET"])
@jwt_required
def get_my_feedback():
    """Retrieve feedback and reports submitted by the logged-in user."""
    user = g.current_user
    reports = list(mongo.db.feedback_reports.find(
        {"$or": [{"user_id": str(user["id"])}, {"email": user.get("email")}]}
    ).sort("created_at", -1))

    for r in reports:
        r["_id"] = str(r["_id"])
        if isinstance(r.get("created_at"), datetime):
            r["created_at"] = r["created_at"].isoformat()
        if isinstance(r.get("updated_at"), datetime):
            r["updated_at"] = r["updated_at"].isoformat()

    return success_response(reports)

@feedback_bp.route("/admin", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_all_feedback_for_admin():
    """Admin view: Retrieve all student feedback, bug reports, and suggestions."""
    category = request.args.get("category", "").strip().lower()
    status = request.args.get("status", "").strip().lower()
    search = request.args.get("search", "").strip()

    query = {}
    if category and category != "all":
        query["category"] = category
    if status and status != "all":
        query["status"] = status
    if search:
        # Literal match: raw input such as "(" was an invalid regex (HTTP 500)
        pattern = re.escape(search)
        query["$or"] = [
            {"student_name": {"$regex": pattern, "$options": "i"}},
            {"student_id": {"$regex": pattern, "$options": "i"}},
            {"room_number": {"$regex": pattern, "$options": "i"}},
            {"email": {"$regex": pattern, "$options": "i"}},
            {"subject": {"$regex": pattern, "$options": "i"}},
            {"message": {"$regex": pattern, "$options": "i"}}
        ]

    reports = list(mongo.db.feedback_reports.find(query).sort("created_at", -1))
    for r in reports:
        r["_id"] = str(r["_id"])
        if isinstance(r.get("created_at"), datetime):
            r["created_at"] = r["created_at"].isoformat()
        if isinstance(r.get("updated_at"), datetime):
            r["updated_at"] = r["updated_at"].isoformat()

    # Aggregate counts
    total_count = mongo.db.feedback_reports.count_documents({})
    pending_count = mongo.db.feedback_reports.count_documents({"status": "pending"})
    resolved_count = mongo.db.feedback_reports.count_documents({"status": "resolved"})
    bug_count = mongo.db.feedback_reports.count_documents({"category": "bug_report"})
    suggestion_count = mongo.db.feedback_reports.count_documents({"category": "suggestion"})

    return success_response({
        "reports": reports,
        "counts": {
            "total": total_count,
            "pending": pending_count,
            "resolved": resolved_count,
            "bugs": bug_count,
            "suggestions": suggestion_count
        }
    })

@feedback_bp.route("/admin/<report_id>/status", methods=["PUT"])
@jwt_required
@roles_required("admin")
def update_feedback_status(report_id):
    """Admin update feedback status and optional reply message."""
    try:
        report = mongo.db.feedback_reports.find_one({"_id": ObjectId(report_id)})
    except Exception:
        return error_response("Invalid report ID format.", 400)

    if not report:
        return error_response("Feedback report not found.", 404)

    data = request.get_json() or {}
    new_status = data.get("status", "").strip().lower()
    admin_reply = data.get("admin_reply", "").strip()

    valid_statuses = ["pending", "reviewed", "resolved"]
    if new_status and new_status not in valid_statuses:
        return error_response("Invalid status value. Allowed: pending, reviewed, resolved.", 400)

    updates = {"updated_at": datetime.now(timezone.utc)}
    if new_status:
        updates["status"] = new_status
    if "admin_reply" in data:
        updates["admin_reply"] = admin_reply

    mongo.db.feedback_reports.update_one({"_id": ObjectId(report_id)}, {"$set": updates})

    # Notify student if admin provided reply or resolved
    try:
        if report.get("email"):
            msg_content = f"Your report '{report.get('subject')}' is now marked as {new_status or report.get('status', 'pending')}."
            if admin_reply:
                msg_content += f" Admin response: {admin_reply}"
            create_in_app_notification(
                recipient_email=report.get("email"),
                recipient_role="student",
                title=f"Report Update: {report.get('subject')[:30]}",
                message=msg_content,
                category="feedback"
            )
    except Exception as e:
        print(f"[FEEDBACK] Student notification error: {e}")

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="FEEDBACK_STATUS_UPDATED",
        target_type="feedback",
        target_id=str(report_id),
        new_values=updates,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, f"Report status successfully updated to '{new_status or report.get('status')}'.")

@feedback_bp.route("/admin/<report_id>", methods=["DELETE"])
@jwt_required
@roles_required("admin")
def delete_feedback(report_id):
    """Admin delete feedback report."""
    try:
        report = mongo.db.feedback_reports.find_one({"_id": ObjectId(report_id)})
    except Exception:
        return error_response("Invalid report ID format.", 400)

    if not report:
        return error_response("Feedback report not found.", 404)

    mongo.db.feedback_reports.delete_one({"_id": ObjectId(report_id)})

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="FEEDBACK_DELETED",
        target_type="feedback",
        target_id=str(report_id),
        previous_values={"subject": report.get("subject"), "student_name": report.get("student_name")},
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Report removed successfully.")
