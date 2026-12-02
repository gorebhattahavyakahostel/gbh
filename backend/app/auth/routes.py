import uuid
import secrets
from bson import ObjectId
from datetime import datetime, timezone, timedelta
from flask import Blueprint, request, g
from app.extensions import mongo
from app.config import Config
from app.common.response import success_response, error_response
from app.common.security import (
    hash_password, verify_password, generate_otp, hash_otp, verify_otp_hash,
    generate_jwt_token, check_rate_limit, reset_rate_limit, is_rate_limited, record_rate_limit_attempt,
    check_otp_cooldown, password_change_fields, validate_strong_password
)
from app.common.auth_middleware import jwt_required, get_current_active_room_info
from app.common.timezone import as_utc
from app.common.validators import is_valid_email
from app.audit.service import log_audit_event
from app.notifications.service import (
    send_email, get_base_email_template, create_in_app_notification, send_activation_email, esc
)

auth_bp = Blueprint("auth", __name__)

def mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    user_part, domain = email.split("@", 1)
    if len(user_part) <= 2:
        masked_user = user_part[0] + "*"
    else:
        masked_user = user_part[:2] + "*" * (len(user_part) - 2)
    return f"{masked_user}@{domain}"

def mask_name(name: str) -> str:
    parts = name.split()
    masked = []
    for p in parts:
        if len(p) <= 2:
            masked.append(p[0] + "*")
        else:
            masked.append(p[:2] + "*" * (len(p) - 2))
    return " ".join(masked)

def otp_cooldown_error():
    return error_response(
        f"An OTP was sent recently. Please wait {Config.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting another.",
        429
    )

def parse_room_number(raw):
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None

@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return error_response("Email and password are required.", 400)

    ip = request.remote_addr or "unknown"
    rate_key = f"login:{ip}:{email}"
    if is_rate_limited(rate_key, Config.LOGIN_MAX_ATTEMPTS, Config.LOGIN_LOCKOUT_MINUTES * 60):
        return error_response("Too many failed login attempts. Please try again after 15 minutes.", 429)

    user = mongo.db.users.find_one({"email": email})
    if not user:
        # Check alias format e.g. messroom206@ghb.com, messroom206@gbh.com, rep206@gbh.local
        import re
        m = re.match(r"^(?:messroom|rep)(\d+)@(ghb\.com|gbh\.com|gbh\.local)$", email)
        if m:
            room_no = int(m.group(1))
            user = mongo.db.users.find_one({"role": "mess_representative", "assigned_room": room_no})

    if not user and ("@ghb.admin" in email or "@gbh.admin" in email):
        # Support interchangeable admin domains: @ghb.admin and @gbh.admin
        alt_email = email.replace("@ghb.admin", "@gbh.admin") if "@ghb.admin" in email else email.replace("@gbh.admin", "@ghb.admin")
        user = mongo.db.users.find_one({"email": alt_email, "role": "admin"})

    if not user:
        record_rate_limit_attempt(rate_key)
        return error_response("Invalid email or password.", 401)

    now_utc = datetime.now(timezone.utc)
    # Check if locked out. MongoDB returns naive datetimes; comparing one with an aware
    # datetime raised TypeError, turning every later login of a once-locked user into a 500.
    lockout = as_utc(user.get("lockout_until"))
    if lockout and lockout > now_utc:
        return error_response("Account temporarily locked due to excessive failed attempts. Please try later.", 403)

    if not verify_password(user.get("password_hash", ""), password):
        record_rate_limit_attempt(rate_key)
        # Increment failed attempts (an expired lockout starts a fresh count)
        failed = (0 if lockout else user.get("failed_login_attempts", 0)) + 1
        update_data = {"failed_login_attempts": failed, "lockout_until": None}
        if failed >= Config.LOGIN_MAX_ATTEMPTS:
            update_data["lockout_until"] = now_utc + timedelta(minutes=Config.LOGIN_LOCKOUT_MINUTES)
        mongo.db.users.update_one({"_id": user["_id"]}, {"$set": update_data})
        return error_response("Invalid email or password.", 401)

    role = user["role"]
    assigned_room = user.get("assigned_room")
    active_room = get_current_active_room_info()
    is_active_room = False
    active_room_number = active_room.get("room_number") if active_room else None

    if role == "mess_representative":
        if assigned_room and active_room_number:
            is_active_room = (int(assigned_room) == int(active_room_number))
        
        # Inactive mess rooms strictly CANNOT log in
        if not is_active_room:
            log_audit_event(
                actor=user["email"],
                actor_role=role,
                action="MESS_LOGIN_REJECTED_INACTIVE_ROOM",
                target_type="user",
                target_id=str(user["_id"]),
                remarks=f"Rejected login attempt for Room {assigned_room}; current active mess room is Room {active_room_number}",
                ip_address=ip
            )
            return error_response(
                f"Access Denied: Mess Room {assigned_room} is not currently active. Only the representative of the active mess room (Room {active_room_number}) can log in.",
                403
            )
        # Ensure active mess room representative user record is active
        if not user.get("is_active"):
            mongo.db.users.update_one({"_id": user["_id"]}, {"$set": {"is_active": True}})
            user["is_active"] = True
    else:
        if not user.get("is_active", True):
            return error_response("This account has been deactivated. Contact administration.", 403)

    # Success: reset lockout
    reset_rate_limit(rate_key)
    mongo.db.users.update_one({"_id": user["_id"]}, {
        "$set": {"failed_login_attempts": 0, "lockout_until": None, "last_login_at": now_utc}
    })

    token_payload = {
        "sub": str(user["_id"]),
        "email": user["email"],
        "role": role,
        "name": user.get("name", ""),
        "assigned_room": assigned_room,
        "student_id": user.get("student_id")
    }
    token = generate_jwt_token(token_payload)

    log_audit_event(
        actor=user["email"],
        actor_role=role,
        action="USER_LOGIN_SUCCESS",
        target_type="user",
        target_id=str(user["_id"]),
        ip_address=ip
    )

    return success_response({
        "token": token,
        "user": {
            "id": str(user["_id"]),
            "email": user["email"],
            "name": user.get("name", ""),
            "role": role,
            "assigned_room": assigned_room,
            "is_active_room": is_active_room,
            "active_room_number": active_room_number,
            "student_id": user.get("student_id")
        }
    }, "Login successful.")

@auth_bp.route("/me", methods=["GET"])
@jwt_required
def get_me():
    user = mongo.db.users.find_one({"email": g.current_user["email"]})
    if not user:
        return error_response("User not found.", 404)

    active_room = get_current_active_room_info()
    active_room_number = active_room.get("room_number") if active_room else None
    assigned_room = user.get("assigned_room")
    is_active_room = False
    if user.get("role") == "mess_representative":
        if assigned_room and active_room_number:
            is_active_room = (int(assigned_room) == int(active_room_number))
        if not is_active_room:
            return error_response(f"Access Denied: Mess Room {assigned_room} is no longer active. Session terminated.", 403)

    student_data = None
    if user.get("role") == "student" and user.get("student_id"):
        student_data = mongo.db.students.find_one({"student_id": user["student_id"]})

    return success_response({
        "user": {
            "id": str(user["_id"]),
            "email": user["email"],
            "name": user.get("name", ""),
            "role": user.get("role"),
            "assigned_room": assigned_room,
            "is_active_room": is_active_room,
            "active_room_number": active_room_number,
            "student_id": user.get("student_id"),
            "student_profile": student_data
        }
    })

@auth_bp.route("/logout", methods=["POST"])
@jwt_required
def logout():
    log_audit_event(
        actor=g.current_user["email"],
        actor_role=g.current_user["role"],
        action="USER_LOGOUT",
        target_type="user",
        target_id=g.current_user["id"],
        ip_address=request.remote_addr or ""
    )
    return success_response(None, "Logged out successfully.")

# -------------------------------------------------------------
# STUDENT ACTIVATION (WITH MANDATORY OTP VERIFICATION)
# -------------------------------------------------------------

@auth_bp.route("/student-activation/info", methods=["GET"])
def get_activation_info():
    """Verify token validity and return masked student info."""
    token = request.args.get("token", "").strip()
    if not token:
        return error_response("Activation token required.", 400)

    now_utc = datetime.now(timezone.utc)
    student = mongo.db.students.find_one({
        "activation_token": token,
        "account_status": "pending_activation",
        "activation_token_expires": {"$gt": now_utc}
    })
    if not student:
        return error_response("Invalid or expired activation token. Contact hostel administration.", 400)

    return success_response({
        "name": student["name"],
        "student_id": student["student_id"],
        "masked_email": mask_email(student["email"]),
        "room_number": student.get("hostel_room_number")
    })

@auth_bp.route("/student-activation/send-otp", methods=["POST"])
def send_activation_otp():
    """Dispatch verification OTP to student's email for password setup & account activation."""
    data = request.get_json() or {}
    token = data.get("token", "").strip()
    if not token:
        return error_response("Activation token is required.", 400)

    now_utc = datetime.now(timezone.utc)
    student = mongo.db.students.find_one({
        "activation_token": token,
        "account_status": "pending_activation",
        "activation_token_expires": {"$gt": now_utc}
    })
    if not student:
        return error_response("Invalid or expired activation link.", 400)

    if not check_otp_cooldown(f"activation:{student['student_id']}"):
        return otp_cooldown_error()

    session_id = str(uuid.uuid4())
    otp = generate_otp(6)
    hashed = hash_otp(otp, session_id)
    expires_at = now_utc + timedelta(minutes=Config.OTP_EXPIRY_MINUTES)

    mongo.db.otp_verifications.insert_one({
        "session_id": session_id,
        "purpose": "student_activation",
        "student_id": student["student_id"],
        "target_email": student["email"],
        "hashed_otp": hashed,
        "attempts": 0,
        "max_attempts": Config.OTP_MAX_ATTEMPTS,
        "expires_at": expires_at,
        "is_verified": False,
        "created_at": now_utc
    })

    # Send OTP to student email via live Gmail SMTP. The OTP must only ever travel by e-mail:
    # copying it into in-app notifications let other logged-in students read it.
    html = f"""
    <p>Hello {esc(student['name'])},</p>
    <p>Your GBH Hostel student profile has been registered.</p>
    <p>To verify your identity and set your account password, enter the verification OTP below:</p>
    <div class="otp-box">{otp}</div>
    <p>This verification OTP is valid for <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>. Do not share it with anyone.</p>
    """
    send_email(
        student["email"],
        "Your Student Account Activation OTP",
        get_base_email_template("Account Activation OTP", html)
    )

    return success_response({
        "session_id": session_id,
        "masked_email": mask_email(student["email"]),
        "dev_hint": f"Dev OTP: {otp}" if Config.DEBUG else ""
    }, f"Activation verification OTP sent to {mask_email(student['email'])}.")

@auth_bp.route("/student-activate", methods=["POST"])
def activate_student():
    """
    Verify activation token, verify OTP, and set initial student password.
    Enforces strict dual check: valid token AND verified email OTP!
    """
    data = request.get_json() or {}
    token = data.get("token", "").strip()
    session_id = data.get("session_id", "").strip()
    otp = data.get("otp", "").strip()
    password = data.get("password", "")

    if not token or not session_id or not otp or not password:
        return error_response("All fields are required: token, session_id, verification OTP, and password.", 400)
    if "confirm_password" in data and data.get("confirm_password") != password:
        return error_response("New password and confirm password do not match.", 400)
    is_valid, _, pwd_err = validate_strong_password(password)
    if not is_valid:
        return error_response(pwd_err, 400)

    now_utc = datetime.now(timezone.utc)
    student = mongo.db.students.find_one({
        "activation_token": token,
        "account_status": "pending_activation",
        "activation_token_expires": {"$gt": now_utc}
    })
    if not student:
        return error_response("Invalid or expired activation link.", 400)

    # Never let activation convert an existing admin / mess representative login
    existing_user = mongo.db.users.find_one({"email": student["email"].lower()})
    if existing_user and existing_user.get("role") != "student":
        return error_response("This email address already belongs to another account. Contact hostel administration.", 409)

    # Verify OTP. The OTP session must belong to the same student as the activation token;
    # otherwise one pending student's own OTP could activate somebody else's account.
    verification = mongo.db.otp_verifications.find_one({
        "session_id": session_id,
        "purpose": "student_activation",
        "student_id": student["student_id"],
        "is_verified": False,
        "expires_at": {"$gt": now_utc}
    })
    if not verification:
        return error_response("Invalid or expired OTP session. Please request a new OTP.", 400)

    if verification.get("attempts", 0) >= verification.get("max_attempts", 3):
        return error_response("Maximum OTP verification attempts exceeded. Please request a new OTP.", 400)

    if not verify_otp_hash(otp, session_id, verification["hashed_otp"]):
        mongo.db.otp_verifications.update_one(
            {"_id": verification["_id"]},
            {"$inc": {"attempts": 1}}
        )
        return error_response("Invalid verification OTP. Please check your email and try again.", 400)

    # Mark OTP as verified
    mongo.db.otp_verifications.update_one(
        {"_id": verification["_id"]},
        {"$set": {"is_verified": True}}
    )

    password_hash = hash_password(password)
    # Activate student account
    mongo.db.students.update_one({"_id": student["_id"]}, {
        "$set": {
            "account_status": "active",
            "email_verified": True,
            "activation_token": None,
            "activation_token_expires": None,
            "activated_at": now_utc,
            "updated_at": now_utc
        }
    })

    # Create or update user login record
    mongo.db.users.update_one(
        {"email": student["email"].lower()},
        {"$set": {
            **password_change_fields(password_hash),
            "email": student["email"].lower(),
            "role": "student",
            "student_id": student["student_id"],
            "name": student["name"],
            "is_active": True,
            "email_verified": True
        },
        "$setOnInsert": {
            "created_at": now_utc
        }},
        upsert=True
    )

    log_audit_event(
        actor=student["email"],
        actor_role="student",
        action="STUDENT_ACCOUNT_ACTIVATED_WITH_OTP",
        target_type="student",
        target_id=student["student_id"],
        remarks="Email verified and password set successfully via OTP",
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Email verified via OTP and password set successfully. You can now log in.")

@auth_bp.route("/student/forgot-password", methods=["POST"])
def student_forgot_password():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    if not email:
        return error_response("Email address is required.", 400)

    # 1. Check if an administrator account matches this email or alias
    admin_user = mongo.db.users.find_one({"email": email, "role": "admin"})
    if not admin_user and ("@ghb.admin" in email or "@gbh.admin" in email):
        alt_email = email.replace("@ghb.admin", "@gbh.admin") if "@ghb.admin" in email else email.replace("@gbh.admin", "@ghb.admin")
        admin_user = mongo.db.users.find_one({"email": alt_email, "role": "admin"})

    if admin_user:
        # Route OTP to administrator's original verified contact email (e.g. shriaigal@gmail.com)
        target_email = admin_user.get("original_email")
        if not target_email and admin_user.get("student_id"):
            st = mongo.db.students.find_one({"student_id": admin_user["student_id"]})
            if st and st.get("email"):
                target_email = st["email"]

        if not target_email or "@ghb.admin" in target_email or "@gbh.admin" in target_email:
            target_email = Config.ADMIN_EMAIL
        if not target_email:
            return error_response(
                "No personal e-mail is on record for this administrator. Ask another administrator to reset the password.",
                400
            )

        if not check_otp_cooldown(f"admin_reset:{admin_user['_id']}"):
            return otp_cooldown_error()

        session_id = str(uuid.uuid4())
        otp = generate_otp(6)
        hashed_otp = hash_otp(otp, session_id)
        now_utc = datetime.now(timezone.utc)
        expires_at = now_utc + timedelta(minutes=Config.OTP_EXPIRY_MINUTES)

        mongo.db.otp_verifications.insert_one({
            "session_id": session_id,
            "purpose": "admin_password_reset",
            "target_user_id": str(admin_user["_id"]),
            "target_email": target_email,
            "login_email": admin_user["email"],
            "hashed_otp": hashed_otp,
            "attempts": 0,
            "max_attempts": Config.OTP_MAX_ATTEMPTS,
            "expires_at": expires_at,
            "is_verified": False,
            "created_at": now_utc
        })

        # Send OTP email to administrator's real email
        admin_name = admin_user.get("name", "Administrator")
        html_content = f"""
        <p>Hello {esc(admin_name)},</p>
        <p>A password reset was requested for your GBH Administrator account (<code>{esc(admin_user['email'])}</code>).</p>
        <div class="otp-box">{otp}</div>
        <p>This verification OTP has been routed to your registered personal email address: <strong>{esc(target_email)}</strong>.</p>
        <p>This OTP is valid for <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>. Do not share it with anyone.</p>
        """
        # The OTP travels by e-mail only; it must never be copied into in-app notifications.
        send_email(target_email, "GBH Admin Password Reset OTP", get_base_email_template("Admin Password Reset", html_content))

        # Mask email for privacy preview
        masked_target = target_email
        if "@" in target_email:
            parts = target_email.split("@")
            u = parts[0]
            masked_u = (u[0] + "***" + u[-1]) if len(u) > 1 else u + "***"
            masked_target = f"{masked_u}@{parts[1]}"

        return success_response({
            "session_id": session_id,
            "sent_to": masked_target,
            "dev_hint": f"OTP sent to {target_email}" if not Config.DEBUG else f"Dev OTP: {otp}"
        }, f"Password reset OTP sent to your verified email ({masked_target}).")

    if not is_valid_email(email):
        return error_response("Valid registered email is required.", 400)

    student = mongo.db.students.find_one({"email": email})
    if not student:
        return error_response("No registered account found with this email address.", 404)

    if student.get("account_status") == "pending_activation":
        # E-mail the activation link instead of returning the secret activation token to
        # whoever typed this address into a public form.
        if not check_otp_cooldown(f"student_email:{email}"):
            return otp_cooldown_error()
        now_utc = datetime.now(timezone.utc)
        token = student.get("activation_token")
        token_expires = as_utc(student.get("activation_token_expires"))
        if not token or not token_expires or token_expires <= now_utc:
            token = secrets.token_urlsafe(32)
            mongo.db.students.update_one({"_id": student["_id"]}, {"$set": {
                "activation_token": token,
                "activation_token_expires": now_utc + timedelta(days=3),
                "updated_at": now_utc
            }})
        base_url = (student.get("activation_base_url") or Config.FRONTEND_URL).rstrip("/")
        send_activation_email(student["name"], email, f"{base_url}/activate?token={token}")
        return error_response(
            f"This account has not been activated yet. A fresh activation link has been e-mailed to {mask_email(email)}.",
            400,
            errors={"pending_activation": True}
        )

    if student.get("account_status") != "active":
        return error_response("This account is inactive. Please contact the hostel administration.", 403)

    if not check_otp_cooldown(f"student_email:{email}"):
        return otp_cooldown_error()

    session_id = str(uuid.uuid4())
    otp = generate_otp(6)
    hashed_otp = hash_otp(otp, session_id)
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(minutes=Config.OTP_EXPIRY_MINUTES)

    mongo.db.otp_verifications.insert_one({
        "session_id": session_id,
        "purpose": "student_password_reset",
        "target_email": email,
        "hashed_otp": hashed_otp,
        "attempts": 0,
        "max_attempts": Config.OTP_MAX_ATTEMPTS,
        "expires_at": expires_at,
        "is_verified": False,
        "created_at": now_utc
    })

    # Send OTP email
    html_content = f"""
    <p>Hello {esc(student['name'])},</p>
    <p>A password reset was requested for your GBH Student Portal account.</p>
    <div class="otp-box">{otp}</div>
    <p>This OTP is valid for <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>. Do not share it with anyone.</p>
    """
    send_email(email, "Student Password Reset OTP", get_base_email_template("Password Reset Request", html_content))

    return success_response({
        "session_id": session_id,
        "dev_hint": f"OTP sent to {email}" if not Config.DEBUG else f"Dev OTP: {otp}"
    }, "OTP sent to registered email.")

@auth_bp.route("/student/reset-password", methods=["POST"])
def student_reset_password():
    data = request.get_json() or {}
    session_id = data.get("session_id", "").strip()
    otp = data.get("otp", "").strip()
    new_password = data.get("new_password", "")

    if not session_id or not otp or not new_password:
        return error_response("Session ID, OTP, and new password are required.", 400)
    if "confirm_password" in data and data.get("confirm_password") != new_password:
        return error_response("New password and confirm password do not match.", 400)
    is_valid, _, pwd_err = validate_strong_password(new_password)
    if not is_valid:
        return error_response(pwd_err, 400)

    now_utc = datetime.now(timezone.utc)
    verification = mongo.db.otp_verifications.find_one({
        "session_id": session_id,
        "purpose": {"$in": ["student_password_reset", "admin_password_reset"]},
        "is_verified": False,
        "expires_at": {"$gt": now_utc}
    })
    if not verification:
        return error_response("Invalid or expired password reset session.", 400)

    if verification.get("attempts", 0) >= verification.get("max_attempts", 3):
        return error_response("Maximum OTP verification attempts exceeded. Please request a new OTP.", 400)

    # Verify OTP
    if not verify_otp_hash(otp, session_id, verification["hashed_otp"]):
        mongo.db.otp_verifications.update_one(
            {"_id": verification["_id"]},
            {"$inc": {"attempts": 1}}
        )
        return error_response("Invalid OTP.", 400)

    # OTP Valid: Update password
    password_hash = hash_password(new_password)

    if verification.get("purpose") == "admin_password_reset":
        target_user_id = verification.get("target_user_id")
        # password_change_fields also clears lockouts and revokes sessions using the old password
        mongo.db.users.update_one(
            {"_id": ObjectId(target_user_id)},
            {"$set": password_change_fields(password_hash)}
        )
        mongo.db.otp_verifications.update_one(
            {"_id": verification["_id"]},
            {"$set": {"is_verified": True}}
        )
        log_audit_event(
            actor=verification.get("login_email", "admin"),
            actor_role="admin",
            action="ADMIN_PASSWORD_RESET_SUCCESS",
            target_type="user",
            target_id=target_user_id,
            ip_address=request.remote_addr or ""
        )
        return success_response(None, "Administrator password reset successfully. You can now log in.")

    # Student password update
    email = verification["target_email"]
    result = mongo.db.users.update_one(
        {"email": email, "role": "student"},
        {"$set": password_change_fields(password_hash)}
    )
    if result.matched_count == 0:
        return error_response("No login account exists for this student yet. Please contact hostel administration.", 404)

    # Invalidate OTP session
    mongo.db.otp_verifications.update_one(
        {"_id": verification["_id"]},
        {"$set": {"is_verified": True}}
    )
    create_in_app_notification(
        email, "student", "Password Changed",
        "Your password was reset with an e-mailed OTP. If this wasn't you, contact the hostel office immediately.",
        "security"
    )

    log_audit_event(
        actor=email,
        actor_role="student",
        action="STUDENT_PASSWORD_RESET_SUCCESS",
        target_type="user",
        target_id=email,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Password reset successfully. You can now log in.")

# -------------------------------------------------------------
# SPECIAL TWO-STUDENT MESS ACCOUNT PASSWORD RECOVERY (SECTION 8)
# -------------------------------------------------------------

@auth_bp.route("/mess-recovery/initiate", methods=["POST"])
def mess_recovery_initiate():
    """
    Step 1: Verify that the mess room is currently active.
    If inactive, strictly reject the recovery process.
    Retrieve eligible students assigned to that active room and return masked identities.
    """
    data = request.get_json() or {}
    room_number_raw = data.get("room_number")
    if not room_number_raw:
        return error_response("Mess room number is required.", 400)

    room_number = parse_room_number(room_number_raw)
    if room_number is None:
        return error_response("Invalid room number format.", 400)

    # Server-side active room verification
    active_room = get_current_active_room_info()
    if not active_room or int(active_room.get("room_number")) != room_number:
        # Inactive rooms cannot perform mess recovery!
        return error_response("Unauthorized: Password recovery is only permitted for the currently active mess room.", 403)

    # Find active students residing in this room
    students = list(mongo.db.students.find({
        "hostel_room_number": room_number,
        "account_status": "active"
    }))

    if len(students) < 2:
        return error_response("Recovery unavailable: Room must have at least 2 active registered students.", 400)

    session_id = str(uuid.uuid4())
    masked_students = []
    for s in students:
        masked_students.append({
            "student_id": s["student_id"],
            "name": mask_name(s.get("name", "")),
            "masked_email": mask_email(s.get("email", ""))
        })

    # Store initiation record with short expiry
    mongo.db.otp_verifications.insert_one({
        "session_id": session_id,
        "purpose": "mess_recovery_session",
        "room_number": room_number,
        "stage": "initiated",
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=Config.OTP_EXPIRY_MINUTES),
        "created_at": datetime.now(timezone.utc)
    })

    return success_response({
        "session_id": session_id,
        "room_number": room_number,
        "eligible_students": masked_students
    }, "Active mess room verified. Select two distinct students for dual OTP verification.")

@auth_bp.route("/mess-recovery/send-otps", methods=["POST"])
def mess_recovery_send_otps():
    """
    Step 2: Generate and send distinct OTPs to two different students.
    Rechecks active room status.
    """
    data = request.get_json() or {}
    session_id = data.get("session_id", "").strip()
    room_number = data.get("room_number")
    student1_id = data.get("student1_id", "").strip()
    student2_id = data.get("student2_id", "").strip()

    if not session_id or not room_number or not student1_id or not student2_id:
        return error_response("Session ID, room number, and both student selections are required.", 400)

    room_number = parse_room_number(room_number)
    if room_number is None:
        return error_response("Invalid room number format.", 400)

    if student1_id == student2_id:
        return error_response("Security violation: Two distinct students must be selected.", 400)

    # Recheck active room
    active_room = get_current_active_room_info()
    if not active_room or int(active_room.get("room_number")) != room_number:
        return error_response("Unauthorized: Room is not currently active.", 403)

    # Verify session
    now_utc = datetime.now(timezone.utc)
    sess_doc = mongo.db.otp_verifications.find_one({
        "session_id": session_id,
        "purpose": "mess_recovery_session",
        "room_number": int(room_number),
        "expires_at": {"$gt": now_utc}
    })
    if not sess_doc:
        return error_response("Invalid or expired recovery session. Please re-initiate.", 400)

    # Verify both students belong to the active room
    s1 = mongo.db.students.find_one({"student_id": student1_id, "hostel_room_number": int(room_number), "account_status": "active"})
    s2 = mongo.db.students.find_one({"student_id": student2_id, "hostel_room_number": int(room_number), "account_status": "active"})

    if not s1 or not s2:
        return error_response("One or both selected students are invalid or do not belong to this active room.", 400)

    if not check_otp_cooldown(f"mess_recovery:{room_number}"):
        return otp_cooldown_error()

    # Generate distinct OTPs
    otp1 = generate_otp(6)
    otp2 = generate_otp(6)
    while otp2 == otp1:
        otp2 = generate_otp(6)

    hash1 = hash_otp(otp1, f"{session_id}:student1")
    hash2 = hash_otp(otp2, f"{session_id}:student2")
    expires_at = now_utc + timedelta(minutes=Config.OTP_EXPIRY_MINUTES)

    mongo.db.otp_verifications.update_one(
        {"_id": sess_doc["_id"]},
        {"$set": {
            "stage": "otps_sent",
            "student1": {"student_id": student1_id, "email": s1["email"], "hash": hash1, "attempts": 0, "verified": False},
            "student2": {"student_id": student2_id, "email": s2["email"], "hash": hash2, "attempts": 0, "verified": False},
            "expires_at": expires_at,
            "updated_at": now_utc
        }}
    )

    # Send emails to both students
    body1 = f"""
    <p>Dear {esc(s1['name'])},</p>
    <p>A password recovery procedure was initiated for <strong>Mess Room {room_number}</strong>.</p>
    <p>Your verification OTP is:</p>
    <div class="otp-box">{otp1}</div>
    <p>This OTP will expire in <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>. Provide this OTP only to authorized mess representatives.</p>
    """
    body2 = f"""
    <p>Dear {esc(s2['name'])},</p>
    <p>A password recovery procedure was initiated for <strong>Mess Room {room_number}</strong>.</p>
    <p>Your verification OTP is:</p>
    <div class="otp-box">{otp2}</div>
    <p>This OTP will expire in <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>. Provide this OTP only to authorized mess representatives.</p>
    """

    send_email(s1["email"], f"Mess Room {room_number} Recovery OTP (Student 1)", get_base_email_template("Mess Account Recovery OTP", body1))
    send_email(s2["email"], f"Mess Room {room_number} Recovery OTP (Student 2)", get_base_email_template("Mess Account Recovery OTP", body2))

    return success_response({
        "session_id": session_id,
        "masked_student1": mask_email(s1["email"]),
        "masked_student2": mask_email(s2["email"])
    }, "Verification OTPs have been sent to both selected students.")

@auth_bp.route("/mess-recovery/verify", methods=["POST"])
def mess_recovery_verify():
    """
    Step 3: Verify both OTPs independently.
    Rechecks active room status.
    If both succeed, permits new password creation for the active mess account.
    """
    data = request.get_json() or {}
    session_id = data.get("session_id", "").strip()
    room_number = data.get("room_number")
    otp1 = data.get("otp1", "").strip()
    otp2 = data.get("otp2", "").strip()
    new_password = data.get("new_password", "")

    if not session_id or not room_number or not otp1 or not otp2 or not new_password:
        return error_response("All fields are required: session_id, room_number, otp1, otp2, new_password.", 400)
    if "confirm_password" in data and data.get("confirm_password") != new_password:
        return error_response("New password and confirm password do not match.", 400)
    is_valid, _, pwd_err = validate_strong_password(new_password)
    if not is_valid:
        return error_response(pwd_err, 400)

    room_number = parse_room_number(room_number)
    if room_number is None:
        return error_response("Invalid room number format.", 400)

    # Recheck active room
    active_room = get_current_active_room_info()
    if not active_room or int(active_room.get("room_number")) != room_number:
        return error_response("Unauthorized: Room is not currently active.", 403)

    now_utc = datetime.now(timezone.utc)
    sess_doc = mongo.db.otp_verifications.find_one({
        "session_id": session_id,
        "purpose": "mess_recovery_session",
        "room_number": int(room_number),
        "stage": "otps_sent",
        "expires_at": {"$gt": now_utc}
    })
    if not sess_doc:
        return error_response("Invalid, expired, or previously completed recovery session.", 400)

    st1 = sess_doc.get("student1", {})
    st2 = sess_doc.get("student2", {})

    # Check attempt limits
    if st1.get("attempts", 0) >= Config.OTP_MAX_ATTEMPTS or st2.get("attempts", 0) >= Config.OTP_MAX_ATTEMPTS:
        return error_response("Maximum OTP verification attempts exceeded. Recovery cancelled.", 400)

    v1 = verify_otp_hash(otp1, f"{session_id}:student1", st1.get("hash", ""))
    v2 = verify_otp_hash(otp2, f"{session_id}:student2", st2.get("hash", ""))

    if not v1 or not v2:
        mongo.db.otp_verifications.update_one(
            {"_id": sess_doc["_id"]},
            {"$inc": {"student1.attempts": 1, "student2.attempts": 1}}
        )
        return error_response("One or both OTPs are incorrect.", 400)

    # Both OTPs verified! Update active mess representative account
    rep_user = mongo.db.users.find_one({"role": "mess_representative", "assigned_room": int(room_number)})
    if not rep_user:
        return error_response("Mess account not found for this room.", 404)

    new_hash = hash_password(new_password)
    # password_change_fields also revokes every session opened with the old password
    mongo.db.users.update_one(
        {"_id": rep_user["_id"]},
        {"$set": password_change_fields(new_hash)}
    )

    # Invalidate session
    mongo.db.otp_verifications.update_one(
        {"_id": sess_doc["_id"]},
        {"$set": {"stage": "completed", "is_verified": True}}
    )

    log_audit_event(
        actor=f"dual_student_recovery_room_{room_number}",
        actor_role="mess_representative",
        action="MESS_PASSWORD_RESET_DUAL_OTP_SUCCESS",
        target_type="mess_account",
        target_id=str(rep_user["_id"]),
        remarks=f"Verified by students {st1.get('student_id')} and {st2.get('student_id')}",
        ip_address=request.remote_addr or ""
    )

    # Notify all admins (role broadcast)
    create_in_app_notification(None, "admin", "Mess Password Reset", f"Room {room_number} password was reset via dual OTP verification.", "security")

    return success_response(None, f"Password for Mess Room {room_number} has been reset successfully. You can now log in.")


@auth_bp.route("/change-password", methods=["POST"])
@jwt_required
def change_password():
    """
    Authenticated self-service password change for Admin, Mess Representative, and Student.
    Requires current_password, new_password, and confirm_password matching strong password policy.
    """
    data = request.get_json() or {}
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")
    confirm_password = data.get("confirm_password", "")

    if not current_password or not new_password or not confirm_password:
        return error_response("Current password, new password, and confirm new password are required.", 400)

    if new_password != confirm_password:
        return error_response("New password and confirm password do not match.", 400)

    is_valid, _, pwd_err = validate_strong_password(new_password)
    if not is_valid:
        return error_response(pwd_err, 400)

    user = mongo.db.users.find_one({"email": g.current_user["email"]})
    if not user:
        return error_response("User account not found.", 404)

    if not verify_password(user.get("password_hash", ""), current_password):
        return error_response("Current password is incorrect.", 400)

    new_hash = hash_password(new_password)
    mongo.db.users.update_one(
        {"_id": user["_id"]},
        {"$set": password_change_fields(new_hash)}
    )

    # Issue a fresh JWT token so the user's current session remains valid while revoking old tokens
    token_payload = {
        "sub": str(user["_id"]),
        "email": user["email"],
        "role": user["role"],
        "name": user.get("name", ""),
        "assigned_room": user.get("assigned_room"),
        "student_id": user.get("student_id")
    }
    fresh_token = generate_jwt_token(token_payload)

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="USER_PASSWORD_CHANGED",
        target_type="user",
        target_id=str(user["_id"]),
        ip_address=request.remote_addr or ""
    )

    return success_response({"token": fresh_token}, "Password changed successfully.")
