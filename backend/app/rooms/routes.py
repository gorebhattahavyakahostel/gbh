from flask import Blueprint, request, g
from datetime import datetime, timezone
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required
from app.audit.service import log_audit_event
from app.common.security import hash_password, password_change_fields, validate_strong_password
from app.common.decimal_util import to_decimal
from app.bills.service import get_bill_split
from app.common.timezone import get_current_billing_period

rooms_bp = Blueprint("rooms", __name__)

@rooms_bp.route("", methods=["GET"])
@jwt_required
def list_rooms():
    """List all 19 mess rooms with representative, active status, student count, and monthly rent."""
    rooms = list(mongo.db.rooms.find().sort("room_number", 1))
    
    # Precompute student counts by room
    pipeline = [
        {"$match": {"account_status": {"$ne": "inactive"}}},
        {"$group": {"_id": "$hostel_room_number", "count": {"$sum": 1}}}
    ]
    counts_raw = list(mongo.db.students.aggregate(pipeline))
    count_map = {}
    for c in counts_raw:
        k = str(c.get("_id", "")).strip()
        count_map[k] = c.get("count", 0)

    for r in rooms:
        r_num = r.get("room_number")
        r_str = str(r_num)
        # Default rent: ₹2000 for 301, ₹1200 standard default
        default_rent = 2000.0 if r_num == 301 else 1200.0
        r["monthly_rent"] = float(to_decimal(r.get("monthly_rent", default_rent)))
        r["student_count"] = count_map.get(r_str, 0) + count_map.get(r_num, 0) if r_str != r_num else count_map.get(r_str, 0)

    return success_response(rooms)

# Fields that must never leave the server with a student record
STUDENT_SECRET_FIELDS = {"activation_token": 0, "activation_token_expires": 0}

@rooms_bp.route("/<int:room_number>/details", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_room_details(room_number):
    """
    Get room details, all residing students, and automatic bill calculation
    based on uploaded expenses for the selected period.
    """
    room = mongo.db.rooms.find_one({"room_number": room_number})
    if not room:
        return error_response(f"Room {room_number} not found.", 404)

    period = request.args.get("period", "").strip() or get_current_billing_period()
    default_rent = 2000.0 if room_number == 301 else 1200.0
    monthly_rent = float(to_decimal(room.get("monthly_rent", default_rent)))

    # Fetch all students living in this room
    residents = list(mongo.db.students.find({
        "hostel_room_number": {"$in": [room_number, str(room_number)]}
    }, STUDENT_SECRET_FIELDS).sort("name", 1))

    # Calculate overall monthly bill split for the period
    bill_split = get_bill_split(period)
    split_students_by_id = {s["student_id"]: s for s in bill_split.get("students", [])}

    student_details = []
    total_days_present = 0
    total_mess_bill = 0.0
    total_room_rent = 0.0
    total_payable = 0.0

    for s in residents:
        s_id = s.get("student_id")
        split_data = split_students_by_id.get(s_id)
        
        if split_data:
            days_in_month = split_data.get("days_in_month", 30)
            reduction_days = split_data.get("reduction_days", 0)
            days_present = split_data.get("days_present", 30)
            food_cost = split_data.get("food_cost", 0.0)
            common_cost = split_data.get("common_cost", 0.0)
            mess_bill = split_data.get("mess_bill", 0.0)
            s_rent = split_data.get("room_rent", monthly_rent)
            s_payable = split_data.get("total_payable", mess_bill + s_rent)
        else:
            # Fallback if student not in active split
            days_in_month = 30
            reduction_days = 0
            days_present = 30
            food_cost = 0.0
            common_cost = bill_split.get("common_charge", 0.0)
            mess_bill = common_cost
            s_rent = monthly_rent
            s_payable = mess_bill + s_rent

        total_days_present += days_present
        total_mess_bill += mess_bill
        total_room_rent += s_rent
        total_payable += s_payable

        student_details.append({
            "student_id": s_id,
            "name": s.get("name", "Student"),
            "email": s.get("email", ""),
            "mobile": s.get("mobile", ""),
            "account_status": s.get("account_status", "active"),
            "days_in_month": days_in_month,
            "reduction_days": reduction_days,
            "days_present": days_present,
            "food_cost": round(food_cost, 2),
            "common_cost": round(common_cost, 2),
            "mess_bill": round(mess_bill, 2),
            "room_rent": round(s_rent, 2),
            "total_payable": round(s_payable, 2)
        })

    return success_response({
        "room_number": room_number,
        "floor": room.get("floor"),
        "is_current_active": room.get("is_current_active", False),
        "monthly_rent": monthly_rent,
        "representative": room.get("representative", {}),
        "period": period,
        "mpd": bill_split.get("mpd", 0.0),
        "common_charge": bill_split.get("common_charge", 0.0),
        "total_food_cost": bill_split.get("total_food_cost", 0.0),
        "total_common_cost": bill_split.get("total_common_cost", 0.0),
        "total_students": len(student_details),
        "summary": {
            "total_days_present": total_days_present,
            "total_mess_bill": round(total_mess_bill, 2),
            "total_room_rent": round(total_room_rent, 2),
            "total_payable": round(total_payable, 2)
        },
        "students": student_details
    })

@rooms_bp.route("/<int:room_number>/rent", methods=["PUT"])
@jwt_required
@roles_required("admin")
def update_room_rent(room_number):
    """Admin updates the fixed monthly rent for a specific room."""
    room = mongo.db.rooms.find_one({"room_number": room_number})
    if not room:
        return error_response(f"Room {room_number} not found.", 404)

    data = request.get_json() or {}
    try:
        new_rent = float(data.get("monthly_rent", 0))
        if new_rent < 0:
            return error_response("Monthly rent cannot be negative.", 400)
    except (ValueError, TypeError):
        return error_response("Valid numeric monthly rent required.", 400)

    # 1. Update room record
    mongo.db.rooms.update_one(
        {"room_number": room_number},
        {"$set": {
            "monthly_rent": new_rent,
            "updated_at": datetime.now(timezone.utc)
        }}
    )

    # 2. Residents paying the room's previous rent follow the new rent. Students with a custom
    #    rent (e.g. Rs 0 for mess-only members) keep it: overwriting it billed them full rent.
    old_rent = to_decimal(room.get("monthly_rent")) if room.get("monthly_rent") is not None else (
        to_decimal("2000.00") if room_number == 301 else to_decimal("1200.00"))
    follower_ids = [
        s["_id"] for s in mongo.db.students.find({"hostel_room_number": {"$in": [room_number, str(room_number)]}})
        if s.get("monthly_rent") is None or to_decimal(s.get("monthly_rent")) == old_rent
    ]
    if follower_ids:
        mongo.db.students.update_many(
            {"_id": {"$in": follower_ids}},
            {"$set": {
                "monthly_rent": new_rent,
                "updated_at": datetime.now(timezone.utc)
            }}
        )

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ROOM_RENT_UPDATED",
        target_type="room",
        target_id=str(room_number),
        new_values={"monthly_rent": new_rent},
        ip_address=request.remote_addr or ""
    )

    return success_response(
        {"room_number": room_number, "monthly_rent": new_rent},
        f"Room {room_number} rent updated to ₹{new_rent:,.2f} per month."
    )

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

    if not new_password:
        return error_response("New password is required.", 400)
    if "confirm_password" in data and data.get("confirm_password") != new_password:
        return error_response("New password and confirm password do not match.", 400)
    is_valid, _, pwd_err = validate_strong_password(new_password)
    if not is_valid:
        return error_response(pwd_err, 400)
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

@rooms_bp.route("", methods=["POST"])
@jwt_required
@roles_required("admin")
def add_room():
    """Admin adds a new mess room to the system."""
    data = request.get_json() or {}
    try:
        room_number = int(data.get("room_number", 0))
        if room_number <= 0:
            return error_response("A valid positive room number is required.", 400)
    except (ValueError, TypeError):
        return error_response("Valid numeric room number is required.", 400)

    # Check if room number already exists
    existing = mongo.db.rooms.find_one({"room_number": room_number})
    if existing:
        return error_response(f"Room {room_number} already exists in the system.", 400)

    floor = data.get("floor")
    if floor is None or floor == "":
        floor = room_number // 100
    else:
        try:
            floor = int(floor)
        except ValueError:
            floor = room_number // 100

    default_rent = 2000.0 if room_number == 301 else 1200.0
    try:
        monthly_rent = float(data.get("monthly_rent", default_rent))
        if monthly_rent < 0:
            return error_response("Monthly rent cannot be negative.", 400)
    except (ValueError, TypeError):
        monthly_rent = default_rent

    now_utc = datetime.now(timezone.utc)
    rep_email = f"messroom{room_number}@ghb.com"
    new_room = {
        "room_number": room_number,
        "floor": floor,
        "monthly_rent": monthly_rent,
        "status": "inactive",
        "is_current_active": False,
        "representative": {
            "name": f"Room {room_number} Representative",
            "email": rep_email,
            "mobile": ""
        },
        "created_at": now_utc,
        "updated_at": now_utc
    }
    mongo.db.rooms.insert_one(new_room)

    # Ensure mess representative user exists for rotation and login
    if not mongo.db.users.find_one({"role": "mess_representative", "assigned_room": room_number}):
        mongo.db.users.insert_one({
            "email": rep_email,
            "password_hash": hash_password(f"MessRep@{room_number}!"),
            "role": "mess_representative",
            "name": f"Room {room_number} Representative",
            "assigned_room": room_number,
            "is_active": False,
            "email_verified": True,
            "created_at": now_utc,
            "updated_at": now_utc
        })

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="ROOM_CREATED",
        target_type="room",
        target_id=str(room_number),
        new_values={"room_number": room_number, "floor": floor, "monthly_rent": monthly_rent},
        ip_address=request.remote_addr or ""
    )

    new_room["_id"] = str(new_room["_id"])
    return success_response(new_room, f"Room {room_number} added successfully.", 201)

@rooms_bp.route("/<int:room_number>/residents", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_room_residents(room_number):
    """
    Fetch all students residing in a specific hostel room (Admin / Mess Rep only).
    Any logged-in student could previously read every room's residents, including the
    secret activation tokens of students who had not activated yet.
    """
    residents = list(mongo.db.students.find({
        "hostel_room_number": {"$in": [room_number, str(room_number)]},
        "account_status": {"$ne": "inactive"}
    }, STUDENT_SECRET_FIELDS).sort("name", 1))

    for r in residents:
        r["_id"] = str(r["_id"])
        if "monthly_rent" in r:
            r["monthly_rent"] = float(to_decimal(r["monthly_rent"]))

    return success_response(residents)
