import re
import secrets
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from flask import Blueprint, request, g
from app.extensions import mongo
from app.config import Config
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required, require_active_mess_room
from app.common.validators import is_valid_email, is_valid_mobile
from app.common.decimal_util import to_decimal, to_decimal128
from app.common.timezone import get_current_billing_period, get_now_local, get_period_bounds, parse_date, is_valid_period
from app.common.security import generate_otp, hash_otp, verify_otp_hash, check_otp_cooldown
from app.common.settings import get_min_reduction_days
from app.audit.service import log_audit_event
from app.notifications.service import send_email, get_base_email_template, send_activation_email, esc
from app.bills.service import student_month_days

# Activation tokens never leave the server in student listings
STUDENT_SECRET_FIELDS = {"activation_token": 0, "activation_token_expires": 0}

def room_rent(room_no):
    """The room's rent: Admin-configured, else Rs 2000 for Room 301 and Rs 1200 otherwise."""
    room = mongo.db.rooms.find_one({"room_number": room_no}) or {}
    if room.get("monthly_rent") is not None:
        return to_decimal(room["monthly_rent"])
    return Decimal("2000.00") if room_no == 301 else Decimal("1200.00")

def _parse_rent(value):
    """Return a non-negative Decimal rent, or None if the value is not a valid amount."""
    try:
        rent = to_decimal(value)
    except Exception:
        return None
    if not rent.is_finite() or rent < Decimal("0.00"):
        return None
    return rent

students_bp = Blueprint("students", __name__)

@students_bp.route("/me/dashboard", methods=["GET"])
@jwt_required
def get_student_dashboard():
    """
    Student Dashboard summary according to Section 9:
    - Personal info
    - Total calendar days in current month
    - Approved reduction days
    - Pending reduction requests count
    - Rejected reduction requests count
    - Date-based remaining billable days (date summary only, no financial bill)
    - Recent reduction requests
    - Notifications
    """
    user = g.current_user
    if user["role"] != "student":
        return error_response("Forbidden: Student role required.", 403)

    student_id = user.get("student_id")
    student = mongo.db.students.find_one({"student_id": student_id})
    if not student:
        return error_response("Student record not found.", 404)

    active_period = get_current_billing_period()
    selected_period = request.args.get("period", "").strip() or active_period
    if not is_valid_period(selected_period):
        selected_period = active_period

    # Count the days of the selected billing month (not merely "today's" calendar month,
    # which can differ right after a handover).
    _, last_day = get_period_bounds(selected_period)
    total_calendar_days = last_day.day

    reductions = list(mongo.db.reductions.find({
        "student_id": student_id,
        "billing_period": selected_period
    }))

    approved_days = 0
    approved_count = 0
    pending_days = 0
    pending_count = 0
    rejected_days = 0
    rejected_count = 0

    for r in reductions:
        status = r.get("status")
        days = int(r.get("total_days", 0))
        if status == "approved":
            approved_days += days
            approved_count += 1
        elif status == "pending":
            pending_days += days
            pending_count += 1
        elif status == "rejected":
            rejected_days += days
            rejected_count += 1

    # Use exactly the bill's day counting (joining/leaving dates, absences spanning months)
    month_days = student_month_days(student, selected_period)
    approved_days = month_days["absence_days"]
    remaining_billable_days = month_days["days_present"]

    # Fetch available periods for student dropdown
    student_periods = mongo.db.reductions.distinct("billing_period", {"student_id": student_id})
    all_periods = sorted(list(set([p for p in student_periods if p] + [active_period])), reverse=True)

    # Recent reductions for the selected period (fallback to all recent if empty)
    period_reductions = list(mongo.db.reductions.find({
        "student_id": student_id,
        "billing_period": selected_period
    }).sort("submitted_at", -1).limit(10))

    if not period_reductions:
        recent_reductions = list(mongo.db.reductions.find({
            "student_id": student_id
        }).sort("submitted_at", -1).limit(5))
    else:
        recent_reductions = period_reductions

    recent_notifications = list(mongo.db.notifications.find({
        "recipient_email": user["email"]
    }).sort("created_at", -1).limit(5))

    return success_response({
        "profile": student,
        "metrics": {
            "billing_period": selected_period,
            "active_billing_period": active_period,
            "available_periods": all_periods,
            "total_calendar_days": total_calendar_days,
            "approved_reduction_days": approved_days,
            "approved_reduction_requests": approved_count,
            "pending_reduction_days": pending_days,
            "pending_reduction_requests": pending_count,
            "rejected_reduction_days": rejected_days,
            "rejected_reduction_requests": rejected_count,
            "remaining_billable_days": remaining_billable_days,
            "min_reduction_days": get_min_reduction_days()
        },
        "recent_reductions": recent_reductions,
        "recent_notifications": recent_notifications
    })

@students_bp.route("", methods=["GET"])
@jwt_required
def list_students():
    """List students with search, room filter, and pagination."""
    user = g.current_user
    # Students cannot list other students
    if user["role"] == "student":
        return error_response("Forbidden: Students cannot access student directory.", 403)

    query = {}
    search = request.args.get("search", "").strip()
    room = request.args.get("room")
    status = request.args.get("status")

    if search:
        # Literal match: raw user input such as "(" used to be an invalid regex (HTTP 500)
        pattern = re.escape(search)
        query["$or"] = [
            {"student_id": {"$regex": pattern, "$options": "i"}},
            {"name": {"$regex": pattern, "$options": "i"}},
            {"email": {"$regex": pattern, "$options": "i"}}
        ]
    if room:
        try:
            query["hostel_room_number"] = int(room)
        except ValueError:
            pass
    if status:
        query["account_status"] = status

    students = list(mongo.db.students.find(query, STUDENT_SECRET_FIELDS).sort("student_id", 1))
    return success_response(students)

@students_bp.route("/<student_id>", methods=["GET"])
@jwt_required
def get_student_profile(student_id):
    """Get single student profile. Enforces strict ownership for student role."""
    user = g.current_user
    if user["role"] == "student" and user.get("student_id") != student_id:
        return error_response("Forbidden: You can only view your own profile.", 403)

    student = mongo.db.students.find_one({"student_id": student_id}, STUDENT_SECRET_FIELDS)
    if not student:
        return error_response("Student not found.", 404)

    return success_response(student)

@students_bp.route("", methods=["POST"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def create_student():
    """Create new student account with automatic Student ID generation and dispatch activation email."""
    data = request.get_json() or {}
    student_id = data.get("student_id", "").strip()
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    mobile = data.get("mobile", "").strip()
    hostel_room_number = data.get("hostel_room_number")
    joining_date = data.get("joining_date", "").strip() or get_now_local().strftime("%Y-%m-%d")
    monthly_rent = data.get("monthly_rent")

    if not all([name, email, mobile, hostel_room_number]):
        return error_response("Full name, email, mobile, and hostel room number are required.", 400)

    if not is_valid_email(email):
        return error_response("Invalid email format.", 400)
    if not is_valid_mobile(mobile):
        return error_response("Invalid 10-digit mobile number.", 400)

    try:
        room_no = int(hostel_room_number)
    except (TypeError, ValueError):
        return error_response("Invalid room number.", 400)

    try:
        parse_date(joining_date)
    except ValueError:
        return error_response("Invalid joining date. Expected YYYY-MM-DD.", 400)

    if monthly_rent in (None, ""):
        # Default to the room's rent (Admin-configured, else Rs 1200 / Rs 2000 for Room 301).
        # A hard-coded 3500 default overrode the room rent in every new student's bill.
        monthly_rent = room_rent(room_no)
    rent = _parse_rent(monthly_rent)
    if rent is None:
        return error_response("Invalid monthly rent amount.", 400)

    # The address must not belong to any student OR any other login (admin, mess rep);
    # activating such a "student" would have overwritten that account's role and password.
    if mongo.db.students.find_one({"email": email}) or mongo.db.users.find_one({"email": email}):
        return error_response(f"Email '{email}' is already registered.", 400)

    # Automatic Student ID generation if not explicitly provided
    if not student_id or student_id.upper() in ["AUTO", "GENERATE", ""]:
        year = datetime.now(timezone.utc).year
        prefix = f"GBH-{year}-"
        # Find highest existing numerical sequence for this prefix
        existing = list(mongo.db.students.find(
            {"student_id": {"$regex": f"^{prefix}\\d+"}},
            {"student_id": 1}
        ))
        max_seq = 0
        for s in existing:
            sid = s.get("student_id", "")
            if sid.startswith(prefix):
                try:
                    num = int(sid[len(prefix):])
                    if num > max_seq:
                        max_seq = num
                except ValueError:
                    pass
        candidate_seq = max_seq + 1
        student_id = f"{prefix}{candidate_seq:03d}"
        # Ensure collision safety
        while mongo.db.students.find_one({"student_id": student_id}):
            candidate_seq += 1
            student_id = f"{prefix}{candidate_seq:03d}"
    else:
        # Check duplicate if custom ID was provided
        if mongo.db.students.find_one({"student_id": student_id}):
            return error_response(f"Student ID '{student_id}' already exists.", 400)

    now_utc = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    token_expires = now_utc + timedelta(days=3)
    # Remember which frontend the creator used so re-sent activation links point to it too
    frontend_base = (request.headers.get("Origin") or Config.FRONTEND_URL).rstrip("/")

    new_student = {
        "student_id": student_id,
        "name": name,
        "email": email,
        "mobile": mobile,
        "hostel_room_number": room_no,
        "joining_date": joining_date,
        "monthly_rent": to_decimal128(rent),
        "account_status": "pending_activation",
        "activation_token": token,
        "activation_token_expires": token_expires,
        "activation_base_url": frontend_base,
        "created_by": g.current_user["email"],
        "created_at": now_utc,
        "updated_at": now_utc
    }
    mongo.db.students.insert_one(new_student)

    # Log audit
    log_audit_event(
        actor=g.current_user["email"],
        actor_role=g.current_user["role"],
        action="STUDENT_CREATED",
        target_type="student",
        target_id=student_id,
        new_values={"name": name, "email": email, "room": room_no, "auto_generated_id": True},
        ip_address=request.remote_addr or ""
    )

    # Send activation email
    send_activation_email(name, email, f"{frontend_base}/activate?token={token}")

    return success_response({"student_id": student_id, "activation_token": token}, "Student account created and activation email dispatched.", 201)

# -------------------------------------------------------------
# SENSITIVE PROFILE EDIT WITH OTP FOR MESS REPRESENTATIVE
# -------------------------------------------------------------

@students_bp.route("/<student_id>/request-edit-otp", methods=["POST"])
@jwt_required
@require_active_mess_room(allow_admin_override=False)
def request_edit_otp(student_id):
    """Active mess rep initiates OTP to student for sensitive profile modifications."""
    student = mongo.db.students.find_one({"student_id": student_id})
    if not student:
        return error_response("Student not found.", 404)

    if not check_otp_cooldown(f"student_edit:{student_id}"):
        return error_response(
            f"An OTP was sent recently. Please wait {Config.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting another.",
            429
        )

    session_id = secrets.token_hex(16)
    otp = generate_otp(6)
    hashed = hash_otp(otp, session_id)
    now_utc = datetime.now(timezone.utc)

    mongo.db.otp_verifications.insert_one({
        "session_id": session_id,
        "purpose": "student_sensitive_edit",
        "student_id": student_id,
        "hashed_otp": hashed,
        "attempts": 0,
        "max_attempts": Config.OTP_MAX_ATTEMPTS,
        "expires_at": now_utc + timedelta(minutes=Config.OTP_EXPIRY_MINUTES),
        "is_verified": False,
        "created_at": now_utc
    })

    # Email OTP to student
    body = f"""
    <p>Hello {esc(student['name'])},</p>
    <p>The Mess Representative is requesting an authorized update to your profile details.</p>
    <p>Provide this verification OTP only if you approve this modification:</p>
    <div class="otp-box">{otp}</div>
    <p>Valid for <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>.</p>
    """
    send_email(student["email"], "Profile Update Authorization OTP", get_base_email_template("Profile Update Authorization", body))

    return success_response({"session_id": session_id}, "OTP sent to student's registered email.")

@students_bp.route("/<student_id>", methods=["PUT"])
@jwt_required
def update_student(student_id):
    """
    Update student profile.
    - Admin can update directly (with audit log).
    - Mess Representative requires verified student OTP session.
    """
    user = g.current_user
    if user["role"] not in ("admin", "mess_representative"):
        return error_response("Forbidden: You cannot modify student profiles.", 403)

    student = mongo.db.students.find_one({"student_id": student_id})
    if not student:
        return error_response("Student not found.", 404)

    data = request.get_json() or {}
    now_utc = datetime.now(timezone.utc)

    if user["role"] == "mess_representative":
        # Check active room
        active_room = mongo.db.rooms.find_one({"is_current_active": True})
        if not active_room or int(active_room.get("room_number")) != int(user.get("assigned_room") or -1):
            return error_response("Unauthorized: Room is not currently active.", 403)

    # 1. Validate every requested change BEFORE the student's OTP is consumed. Invalid values
    #    used to be dropped silently: the call reported success and still burned the OTP.
    updates = {}

    # E-mail changes (Admin only): validated here, applied after the update is saved
    old_email = (student.get("email") or "").lower()
    new_email = str(data.get("email") or "").strip().lower()
    email_updated = bool(new_email) and new_email != old_email
    if email_updated:
        if user["role"] != "admin":
            return error_response("Only administrators can update student email addresses.", 403)
        if not is_valid_email(new_email):
            return error_response("Invalid email format for student email.", 400)
        # Check uniqueness across students and users
        conflict_student = mongo.db.students.find_one({"email": new_email, "student_id": {"$ne": student_id}})
        conflict_user = mongo.db.users.find_one({"email": new_email, "student_id": {"$ne": student_id}})
        if conflict_student or conflict_user:
            return error_response(f"Email '{new_email}' is already associated with another account.", 400)

    if data.get("name") is not None:
        new_name = str(data["name"]).strip()
        if not new_name:
            return error_response("Student name cannot be empty.", 400)
        updates["name"] = new_name
    if data.get("mobile") is not None:
        new_mobile = str(data["mobile"]).strip()
        if not is_valid_mobile(new_mobile):
            return error_response("Invalid 10-digit mobile number.", 400)
        updates["mobile"] = new_mobile
    if data.get("hostel_room_number") not in (None, ""):
        try:
            requested_room = int(data["hostel_room_number"])
        except (TypeError, ValueError):
            return error_response("Invalid room number.", 400)
        if requested_room <= 0:
            return error_response("Invalid room number.", 400)
        if str(requested_room) != str(student.get("hostel_room_number")):
            updates["hostel_room_number"] = requested_room
    if data.get("monthly_rent") not in (None, ""):
        rent = _parse_rent(data["monthly_rent"])
        if rent is None:
            return error_response("Invalid monthly rent amount.", 400)
        updates["monthly_rent"] = to_decimal128(rent)

    # Rent goes by the room the student lives in when the bill is made: a room change picks up
    # the new room's rent, unless the student pays a custom rent (e.g. Rs 0 for mess-only members).
    old_room = student.get("hostel_room_number")
    new_room = updates.get("hostel_room_number")
    if new_room is not None and str(new_room) != str(old_room):
        current_rent = student.get("monthly_rent")
        pays_room_rent = current_rent is None or to_decimal(current_rent) == room_rent(int(old_room or 0))
        submitted_rent = updates.get("monthly_rent")
        if pays_room_rent and (submitted_rent is None or current_rent is None or
                               to_decimal(submitted_rent) == to_decimal(current_rent)):
            updates["monthly_rent"] = to_decimal128(room_rent(new_room))

    # Leaving the hostel: billed for the month they leave (no advance rent), dropped afterwards
    if "vacated_on" in data:
        raw_vacated = str(data.get("vacated_on") or "").strip()
        if raw_vacated:
            try:
                left_on = parse_date(raw_vacated)
            except ValueError:
                return error_response("Invalid leaving date. Expected YYYY-MM-DD.", 400)
            try:
                joined_on = parse_date(str(student.get("joining_date") or "")[:10])
            except ValueError:
                joined_on = None
            if joined_on and left_on < joined_on:
                return error_response("The leaving date cannot be before the joining date.", 400)
            if raw_vacated != student.get("vacated_on"):
                updates["vacated_on"] = raw_vacated
        elif student.get("vacated_on"):
            updates["vacated_on"] = None
    new_status = data.get("account_status")
    # An e-mail change resets the account to pending_activation for self-verification instead
    if not email_updated and new_status is not None and new_status != student.get("account_status"):
        if new_status not in ("active", "inactive"):
            return error_response("Account status must be 'active' or 'inactive'.", 400)
        if student.get("account_status") == "pending_activation":
            # The login account only exists after activation; marking the profile "active"
            # here left the student unable to activate or log in at all.
            return error_response("This student has not activated the account yet. Its status can be changed after activation.", 400)
        updates["account_status"] = new_status

    if not updates and not email_updated:
        return error_response("No profile changes were supplied.", 400)

    # 2. Mess representatives need the student's OTP authorization
    if user["role"] == "mess_representative":
        session_id = str(data.get("session_id") or "").strip()
        otp = str(data.get("otp") or "").strip()
        if not session_id or not otp:
            return error_response("OTP and Session ID are required for mess representative profile updates.", 400)

        verification = mongo.db.otp_verifications.find_one({
            "session_id": session_id,
            "student_id": student_id,
            "purpose": "student_sensitive_edit",
            "is_verified": False,
            "expires_at": {"$gt": now_utc}
        })
        if not verification:
            return error_response("Invalid or expired student authorization OTP.", 400)
        if verification.get("attempts", 0) >= verification.get("max_attempts", Config.OTP_MAX_ATTEMPTS):
            return error_response("Maximum OTP verification attempts exceeded. Please request a new OTP.", 400)
        if not verify_otp_hash(otp, session_id, verification["hashed_otp"]):
            mongo.db.otp_verifications.update_one({"_id": verification["_id"]}, {"$inc": {"attempts": 1}})
            return error_response("Invalid or expired student authorization OTP.", 400)

        # Mark OTP used
        mongo.db.otp_verifications.update_one({"_id": verification["_id"]}, {"$set": {"is_verified": True}})

    if email_updated:
        token = secrets.token_urlsafe(32)
        frontend_base = (request.headers.get("Origin") or Config.FRONTEND_URL).rstrip("/")
        updates.update({
            "email": new_email,
            "account_status": "pending_activation",
            "email_verified": False,
            "activation_token": token,
            "activation_token_expires": now_utc + timedelta(days=3),
            "activation_base_url": frontend_base
        })

    updates["updated_at"] = now_utc
    mongo.db.students.update_one({"student_id": student_id}, {"$set": updates})

    # Keep the login account in sync; a deactivated student could previously still log in.
    user_sync = {}
    if updates.get("account_status") in ("active", "inactive"):
        user_sync["is_active"] = updates["account_status"] == "active"
    if "name" in updates:
        user_sync["name"] = updates["name"]
    if email_updated:
        # Point the login record at the new address and require verification
        user_sync["email"] = new_email
        user_sync["email_verified"] = False
    if user_sync:
        user_sync["updated_at"] = now_utc
        mongo.db.users.update_one({"student_id": student_id, "role": "student"}, {"$set": user_sync})

    if email_updated:
        # Send verification link to student's new email address
        activation_url = f"{updates['activation_base_url']}/activate?token={updates['activation_token']}"
        html_body = f"""
        <p>Hello {esc(student.get('name', 'Student'))},</p>
        <p>The hostel administration has updated your registered email address on the GBH Portal to <strong>{esc(new_email)}</strong>.</p>
        <p>To verify this new email address and confirm your account, please click the button below:</p>
        <div style="text-align: center; margin: 25px 0;">
          <a href="{esc(activation_url)}" style="background-color: #2563eb; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">
            Verify Email Address & Confirm Account
          </a>
        </div>
        <p style="font-size:12px; color:#64748b;">Or paste this link into your browser:<br/>{esc(activation_url)}</p>
        <p style="font-size:12px; color:#94a3b8;">This verification link is valid for 3 days.</p>
        """
        send_email(new_email, "Verify Your Updated GBH Email Address", get_base_email_template("Email Verification Required", html_body))

    # Log audit
    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="STUDENT_PROFILE_UPDATED",
        target_type="student",
        target_id=student_id,
        previous_values={
            "name": student.get("name"),
            "mobile": student.get("mobile"),
            "email": old_email,
            "hostel_room_number": student.get("hostel_room_number"),
            "account_status": student.get("account_status")
        },
        # The activation token is a secret and must not be written to the audit trail
        new_values={k: v for k, v in updates.items() if k != "activation_token"},
        remarks=data.get("remarks", "") + (" (Email updated, verification email dispatched to student)" if email_updated else ""),
        ip_address=request.remote_addr or ""
    )

    msg = "Student profile updated successfully. A verification link has been emailed to the new address for student self-verification." if email_updated else "Student profile updated successfully."
    return success_response(None, msg)

@students_bp.route("/<student_id>", methods=["DELETE"])
@jwt_required
@roles_required("admin")
def delete_student(student_id):
    """
    Admin permanently deletes a student record and associated user login account.
    Fully audited in the security logs.
    """
    student = mongo.db.students.find_one({"student_id": student_id})
    if not student:
        return error_response("Student not found.", 404)

    email = student.get("email", "").lower()
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "Administrative deletion by Warden")

    # If this student is also a student admin, cascade remove the admin account
    linked_admin = mongo.db.users.find_one({
        "role": "admin",
        "is_student_admin": True,
        "$or": [{"student_id": student_id}, {"original_email": email}]
    })
    if linked_admin and str(linked_admin["_id"]) == str(g.current_user["id"]):
        # Deleting your own student record would silently delete your own admin login
        return error_response("You cannot delete your own student record while logged in with its administrator account.", 400)
    if linked_admin:
        student_admin_count = mongo.db.users.count_documents({"role": "admin", "is_student_admin": True})
        if student_admin_count <= 1:
            return error_response(
                "Cannot delete student: This student is the only active student administrator. At least one student administrator must remain active.",
                400
            )
        mongo.db.users.delete_one({"_id": linked_admin["_id"]})

    # 1. Delete student profile
    mongo.db.students.delete_one({"student_id": student_id})

    # 2. Delete associated student user login account
    if email:
        mongo.db.users.delete_one({"email": email, "role": "student"})

    # 3. Clean up OTPs and pending reductions
    mongo.db.otp_verifications.delete_many({"student_id": student_id})
    mongo.db.reductions.delete_many({"student_id": student_id, "status": "pending"})

    # 4. Record audit event
    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="STUDENT_AND_USER_DELETED",
        target_type="student",
        target_id=student_id,
        previous_values={
            "name": student.get("name"),
            "email": email,
            "room": student.get("hostel_room_number")
        },
        remarks=reason,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, f"Student {student.get('name')} ({student_id}) and user account permanently deleted.")
