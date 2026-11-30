from datetime import datetime, timezone
from app.config import Config
from app.extensions import mongo
from app.common.security import hash_password
from app.common.timezone import get_current_billing_period
from app.common.decimal_util import to_decimal128

ALL_ROOM_NUMBERS = [
    102, 103, 104, 105, 106, 107,
    202, 203, 204, 205, 206, 207,
    301, 302, 303, 304, 305, 306, 307
]

# Room that starts as the active mess room on a brand-new installation
DEFAULT_ACTIVE_ROOM = 206

DEFAULT_EXPENSE_CATEGORIES = [
    "Vegetables and coconut",
    "Provisions",
    "Milk",
    "Gas cylinders",
    "Cook salary",
    "Additional cook salary",
    "Sweeper salary",
    "Electricity",
    "Paper bill",
    "Cleaning accessories",
    "Waste disposal",
    "Other"
]

def init_indexes():
    """Create MongoDB indexes for performance and data integrity."""
    db = mongo.db
    # Users
    db.users.create_index("email", unique=True)
    db.users.create_index("role")

    # Students
    db.students.create_index("student_id", unique=True)
    db.students.create_index("email", unique=True)
    db.students.create_index("hostel_room_number")

    # Rooms
    db.rooms.create_index("room_number", unique=True)
    db.rooms.create_index("is_current_active")

    # Reductions
    db.reductions.create_index([("student_id", 1), ("from_date", 1), ("to_date", 1)])
    db.reductions.create_index("billing_period")
    db.reductions.create_index("status")

    # Expenses
    db.monthly_expenses.create_index([("room_number", 1), ("billing_period", 1)])
    db.monthly_expenses.create_index("expense_date")
    db.monthly_expenses.create_index("category")

    # Audit & OTP
    db.audit_logs.create_index([("timestamp", -1)])
    db.otp_verifications.create_index("session_id")
    db.otp_verifications.create_index("expires_at", expireAfterSeconds=0) # TTL index for auto cleanup

def seed_database():
    """
    Idempotently initialise the database. Runs on every server start, so it must only
    INSERT missing data and never overwrite live state (active room, rotations, accounts).
    Demo accounts and students are created only on a brand-new installation.
    """
    db = mongo.db
    init_indexes()

    current_period = get_current_billing_period()
    now_utc = datetime.now(timezone.utc)
    is_fresh_install = db.rooms.count_documents({}) == 0

    # 1. System Settings
    if not db.settings.find_one({"key": "system_config"}):
        db.settings.insert_one({
            "key": "system_config",
            "hostel_name": "Govt Boys Hostel (GBH)",
            "institution_name": "Premier Engineering Institution",
            "contact_email": "warden@gbh.local",
            "contact_phone": "9876543210",
            "min_reduction_days": Config.MIN_REDUCTION_DAYS,
            "report_window_days_before_end": Config.REPORT_WINDOW_DAYS_BEFORE_END,
            "expense_categories": DEFAULT_EXPENSE_CATEGORIES,
            "updated_at": now_utc
        })

    # 2. Ensure all 19 rooms exist. Existing rooms are left untouched: overwriting their
    #    status here used to undo every mess rotation whenever the server restarted.
    for r_num in ALL_ROOM_NUMBERS:
        db.rooms.update_one(
            {"room_number": r_num},
            {"$setOnInsert": {
                "room_number": r_num,
                "floor": int(str(r_num)[0]),
                "status": "inactive",
                "is_current_active": False,
                "active_billing_period": None,
                "activation_date": None,
                "created_at": now_utc,
                "updated_at": now_utc
            }},
            upsert=True
        )

    # Exactly one room is active; bootstrap the default room on a fresh install only.
    if is_fresh_install:
        db.rooms.update_one(
            {"room_number": DEFAULT_ACTIVE_ROOM},
            {"$set": {
                "status": "active",
                "is_current_active": True,
                "active_billing_period": current_period,
                "activation_date": now_utc,
                "updated_at": now_utc
            }}
        )

    # 3. Bootstrap an Admin account only when no admin exists at all
    if db.users.count_documents({"role": "admin"}) == 0 and not db.users.find_one({"email": "admin@gbh.local"}):
        db.users.insert_one({
            "email": "admin@gbh.local",
            "password_hash": hash_password("Admin@GBH2026!"),
            "role": "admin",
            "name": "Hostel Warden (Admin)",
            "is_active": True,
            "created_at": now_utc,
            "updated_at": now_utc
        })

    # 4. Demo data for a brand-new installation. Re-creating it on every start resurrected
    #    deleted demo accounts (with their published passwords).
    if is_fresh_install:
        _seed_demo_accounts(db, now_utc)

    # 5. Seed active billing period
    if not db.billing_periods.find_one({"period": current_period}):
        db.billing_periods.insert_one({
            "period": current_period,
            "active_room": DEFAULT_ACTIVE_ROOM,
            "status": "active",
            "started_at": now_utc,
            "created_at": now_utc
        })

def _seed_demo_accounts(db, now_utc):
    # Active Mess Representative for Room 206
    rep_email = "rep206@gbh.local"
    if not db.users.find_one({"email": rep_email}):
        db.users.insert_one({
            "email": rep_email,
            "password_hash": hash_password("MessRep@206!"),
            "role": "mess_representative",
            "name": "Room 206 Representative",
            "assigned_room": 206,
            "is_active": True,
            "created_at": now_utc,
            "updated_at": now_utc
        })
    db.rooms.update_one(
        {"room_number": 206},
        {"$set": {
            "representative": {
                "name": "Room 206 Representative",
                "email": rep_email,
                "mobile": "9876543206"
            }
        }}
    )

    # Inactive Mess Representative for Room 205 (for testing inactive blocking)
    rep_205_email = "rep205@gbh.local"
    if not db.users.find_one({"email": rep_205_email}):
        db.users.insert_one({
            "email": rep_205_email,
            "password_hash": hash_password("MessRep@205!"),
            "role": "mess_representative",
            "name": "Room 205 Representative",
            "assigned_room": 205,
            "is_active": True,
            "created_at": now_utc,
            "updated_at": now_utc
        })

    # Students (including students residing in Room 206 for 2-student OTP verification!)
    seed_students = [
        {
            "student_id": "GBH-2026-001",
            "name": "Aarav Sharma",
            "email": "aarav.sharma@gbh.local",
            "mobile": "9812345671",
            "hostel_room_number": 206,
            "joining_date": "2026-01-10",
            "monthly_rent": to_decimal128("3500.00"),
            "account_status": "active",
            "password": "Student@GBH001!"
        },
        {
            "student_id": "GBH-2026-002",
            "name": "Rohan Verma",
            "email": "rohan.verma@gbh.local",
            "mobile": "9812345672",
            "hostel_room_number": 206,
            "joining_date": "2026-01-10",
            "monthly_rent": to_decimal128("3500.00"),
            "account_status": "active",
            "password": "Student@GBH002!"
        },
        {
            "student_id": "GBH-2026-003",
            "name": "Karthik Nair",
            "email": "karthik.nair@gbh.local",
            "mobile": "9812345673",
            "hostel_room_number": 102,
            "joining_date": "2026-02-01",
            "monthly_rent": to_decimal128("3200.00"),
            "account_status": "active",
            "password": "Student@GBH003!"
        },
        {
            "student_id": "GBH-2026-004",
            "name": "Vikram Patel",
            "email": "vikram.patel@gbh.local",
            "mobile": "9812345674",
            "hostel_room_number": 305,
            "joining_date": "2026-02-15",
            "monthly_rent": to_decimal128("3200.00"),
            "account_status": "active",
            "password": "Student@GBH004!"
        }
    ]

    for s in seed_students:
        s_email = s["email"]
        if not db.students.find_one({"student_id": s["student_id"]}):
            doc = s.copy()
            pwd = doc.pop("password")
            doc["created_at"] = now_utc
            doc["updated_at"] = now_utc
            db.students.insert_one(doc)

            # Create user account for student
            if not db.users.find_one({"email": s_email}):
                db.users.insert_one({
                    "email": s_email,
                    "password_hash": hash_password(pwd),
                    "role": "student",
                    "student_id": s["student_id"],
                    "name": s["name"],
                    "is_active": True,
                    "created_at": now_utc,
                    "updated_at": now_utc
                })
