from flask import Blueprint, request, g
from datetime import datetime, timezone
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required
from app.audit.service import log_audit_event
from app.common.security import hash_password, password_change_fields

rooms_bp = Blueprint("rooms", __name__)

@rooms_bp.route("", methods=["GET"])
@jwt_required
def list_rooms():
    """List all 19 mess rooms with representative and active status."""
    rooms = list(mongo.db.rooms.find().sort("room_number", 1))
    return success_response(rooms)

@rooms_bp.route("/<int:room_number>", methods=["PUT"])
@jwt_required
@roles_required("admin")
def update_room(room_number):
    """Admin updates room representative details."""
    room = mongo.db.rooms.find_one({"room_number": room_number})
    if not room:
        return error_response(f"Room {room_number} not found.", 404)

    data = request.get_json() or {}
    rep_data = data.get("representative", {})

    updates = {
        "representative": {
            "name": rep_data.get("name", "").strip(),
            "email": rep_data.get("email", "").strip().lower(),
            "mobile": rep_data.get("mobile", "").strip()
        },
        "updated_at": datetime.now(timezone.utc)
    }

    mongo.db.rooms.update_one({"room_number": room_number}, {"$set": updates})

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ROOM_DETAILS_UPDATED",
        target_type="room",
        target_id=str(room_number),
        new_values=updates,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, f"Room {room_number} details updated successfully.")

@rooms_bp.route("/mess-accounts", methods=["GET"])
@jwt_required
@roles_required("admin")
def list_mess_accounts():
    """List all mess representative accounts."""
    accounts = list(mongo.db.users.find({"role": "mess_representative"}, {"password_hash": 0}).sort("assigned_room", 1))
    return success_response(accounts)

@rooms_bp.route("/mess-accounts/<int:room_number>/reset", methods=["POST"])
@jwt_required
@roles_required("admin")
def admin_reset_mess_account(room_number):
    """Authorized Admin reset of a mess account password."""
    data = request.get_json() or {}
    new_password = data.get("new_password", "")
    remarks = data.get("remarks", "").strip()

    if not new_password or len(new_password) < 8:
        return error_response("Password must be at least 8 characters long.", 400)
    if not remarks:
        return error_response("Mandatory administrative remarks required for password reset.", 400)

    user = mongo.db.users.find_one({"role": "mess_representative", "assigned_room": room_number})
    if not user:
        return error_response(f"Mess representative account for Room {room_number} not found.", 404)

    new_hash = hash_password(new_password)
    # Also clears any login lockout and revokes sessions opened with the old password
    mongo.db.users.update_one({"_id": user["_id"]}, {
        "$set": password_change_fields(new_hash)
    })

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ADMIN_MESS_ACCOUNT_PASSWORD_RESET",
        target_type="mess_account",
        target_id=str(room_number),
        remarks=remarks,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, f"Mess account for Room {room_number} has been reset by Admin.")
