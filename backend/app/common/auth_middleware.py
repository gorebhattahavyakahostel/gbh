from functools import wraps
from flask import request, g
from app.common.response import error_response
from app.common.security import decode_jwt_token
from app.common.timezone import get_current_billing_period, as_utc
from app.extensions import mongo
from app.audit.service import log_audit_event

def get_current_active_room_info():
    """
    Retrieve current active room from MongoDB.
    Returns dict or None.
    """
    return mongo.db.rooms.find_one(
        {"is_current_active": True},
        {"_id": 0, "room_number": 1, "active_billing_period": 1, "status": 1}
    )

def jwt_required(f):
    """
    Ensure the request contains a valid Bearer JWT.
    Attaches user data to flask.g.current_user.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header or not auth_header.startswith("Bearer "):
            return error_response("Authentication token required.", 401)
        
        token = auth_header.split(" ", 1)[1].strip()
        try:
            payload = decode_jwt_token(token)
            # Recheck user active status from DB using minimal projection
            user = mongo.db.users.find_one(
                {"email": payload.get("email"), "is_active": True},
                {
                    "_id": 1, "email": 1, "role": 1, "name": 1,
                    "assigned_room": 1, "student_id": 1, "password_changed_at": 1
                }
            )
            if not user:
                return error_response("User account is inactive or no longer exists.", 401)

            # Tokens issued before the latest password change (e.g. a dual-OTP mess recovery
            # or an admin reset) are revoked, so whoever knew the old password loses access.
            changed_at = as_utc(user.get("password_changed_at"))
            issued_at = payload.get("iat")
            if changed_at and issued_at is not None and int(issued_at) < int(changed_at.timestamp()):
                return error_response("Session expired after a password change. Please log in again.", 401)

            # If mess representative, verify room is currently active
            if user.get("role") == "mess_representative":
                active_room = get_current_active_room_info()
                active_num = active_room.get("room_number") if active_room else None
                user_room = user.get("assigned_room")
                if not active_num or not user_room or int(user_room) != int(active_num):
                    return error_response(f"Access Denied: Mess Room {user_room} is no longer active. Session terminated.", 403)
            
            g.current_user = {
                "id": str(user["_id"]),
                "email": user["email"],
                "role": user["role"],
                "name": user.get("name", ""),
                "assigned_room": user.get("assigned_room"),
                "student_id": user.get("student_id")
            }
        except Exception as e:
            return error_response("Invalid or expired authentication token.", 401)
        
        return f(*args, **kwargs)
    return decorated

def roles_required(*allowed_roles):
    """
    Ensure user has one of the allowed roles.
    Must be decorated after @jwt_required.
    """
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if not user or user.get("role") not in allowed_roles:
                return error_response("Forbidden: You lack necessary permissions for this resource.", 403)
            return f(*args, **kwargs)
        return decorated
    return decorator

def require_active_mess_room(allow_admin_override=True):
    """
    CRITICAL BUSINESS RULE:
    Enforce that ONLY the representative of the currently active mess room can perform this operation.
    Admin may override if allow_admin_override=True (and the action is audited).
    Inactive rooms are strictly rejected with a safe authorization error.
    """
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if not user:
                return error_response("Authentication required.", 401)

            # Admin check
            if user.get("role") == "admin":
                if allow_admin_override:
                    # Audit state-changing overrides only; logging every read flooded the
                    # audit trail (each admin page load wrote an entry).
                    if request.method not in ("GET", "HEAD", "OPTIONS"):
                        log_audit_event(
                            actor=user["email"],
                            actor_role="admin",
                            action="ADMIN_MESS_OPERATION_OVERRIDE",
                            target_type="system",
                            target_id="active_room_check",
                            remarks=f"Admin performed mess operation {request.method} {request.path}",
                            ip_address=request.remote_addr or ""
                        )
                    return f(*args, **kwargs)
                return error_response("Forbidden: This action cannot be performed by Admin directly.", 403)

            # Mess Representative check
            if user.get("role") != "mess_representative":
                return error_response("Forbidden: Mess representative access required.", 403)

            user_room = user.get("assigned_room")
            if not user_room:
                return error_response("Unauthorized: No mess room assigned to this representative.", 403)

            active_room_doc = get_current_active_room_info()
            if not active_room_doc:
                return error_response("Unauthorized: No mess room is currently active in the system.", 403)

            active_room_number = active_room_doc.get("room_number")
            if int(user_room) != int(active_room_number):
                # Inactive room strictly blocked!
                return error_response("Unauthorized: Room is not currently active for mess operations.", 403)

            # Store active room info in flask.g for route handlers
            g.active_room = active_room_doc
            g.billing_period = get_current_billing_period()

            return f(*args, **kwargs)
        return decorated
    return decorator
