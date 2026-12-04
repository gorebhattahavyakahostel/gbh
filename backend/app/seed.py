import logging
import secrets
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
    db.monthly_expenses.create_index("session_id")
    db.monthly_expenses.create_index("expense_date")
    db.monthly_expenses.create_index("category")

    # Mess Sessions
    db.mess_sessions.create_index("session_id", unique=True)
    db.mess_sessions.create_index("status")
    db.mess_sessions.create_index([("billing_period", 1), ("room_number", 1)])

    # Frozen bills of months already sent to students: one per month
    db.bill_snapshots.create_index("period", unique=True)

    # Monthly Institutional Archive Reports (one unique report per reporting year/month & period)
    db.monthly_archive_reports.create_index([("year", 1), ("month", 1)], unique=True)
    db.monthly_archive_reports.create_index("period", unique=True)
    db.monthly_archive_reports.create_index("status")
    db.monthly_archive_reports.create_index("approval_deadline_at")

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
            "hostel_name": "Gore Bhatta Havyaka Hostel (GBH)",
            "institution_name": "Gore Bhatta Havyaka Hostel (GBH)",
            "contact_email": Config.MAIL_FROM or "office@gbh-hostel.edu",
            "contact_phone": "9876543210",
            "min_reduction_days": Config.MIN_REDUCTION_DAYS,
            "report_window_days_before_end": Config.REPORT_WINDOW_DAYS_BEFORE_END,
            "expense_categories": DEFAULT_EXPENSE_CATEGORIES,
            "rotation_sequence": list(ALL_ROOM_NUMBERS),
            "auto_rotation_enabled": True,
            "rotation_wrap_around": True,
            "updated_at": now_utc
        })
    else:
        db.settings.update_one(
            {"key": "system_config", "rotation_sequence": {"$exists": False}},
            {"$set": {
                "rotation_sequence": list(ALL_ROOM_NUMBERS),
                "auto_rotation_enabled": True,
                "rotation_wrap_around": True,
            }}
        )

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

    # 3. Bootstrap an Admin account only when no admin exists at all. No password is written in
    #    the code (the repository is public): ADMIN_INITIAL_PASSWORD, the DEMO_PASSWORD of a demo
    #    database, or a random password written once to the server log.
    if db.users.count_documents({"role": "admin"}) == 0 and not db.users.find_one({"email": "admin@gbh.local"}):
        if Config.ADMIN_INITIAL_PASSWORD:
            admin_password = Config.ADMIN_INITIAL_PASSWORD
        elif _demo_data_enabled():
            admin_password = _demo_password()
        else:
            admin_password = secrets.token_urlsafe(12) + "Aa1!"
            logging.getLogger(__name__).warning(
                "Created the first Admin account admin@gbh.local with password %s - log in and change it now.",
                admin_password,
            )
        db.users.insert_one({
            "email": "admin@gbh.local",
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "name": "Hostel Warden (Admin)",
            "is_active": True,
            "created_at": now_utc,
            "updated_at": now_utc
        })

    # 4. Demo data for a brand-new installation. Re-creating it on every start resurrected
    #    deleted demo accounts (with their published passwords), and re-seeding expenses
    #    "whenever the collection is empty" would bring fake bills back after a Storage purge.
    #    Only for demo/test databases: on a real one these were accounts with public passwords.
    if is_fresh_install and _demo_data_enabled():
        _seed_demo_accounts(db, now_utc)
        _seed_sample_expenses(db, now_utc)

    # 5. Seed active billing period
    if not db.billing_periods.find_one({"period": current_period}):
        db.billing_periods.insert_one({
            "period": current_period,
            "active_room": DEFAULT_ACTIVE_ROOM,
            "status": "active",
            "started_at": now_utc,
            "created_at": now_utc
        })

    # 6. Reconcile sessions & process any pending calendar-month auto-rotation
    from app.rotations.session_service import reconcile_legacy_sessions_and_periods, process_pending_monthly_rotation
    reconcile_legacy_sessions_and_periods()
    process_pending_monthly_rotation()

def _demo_data_enabled() -> bool:
    """Demo accounts (published passwords) only on in-memory or DEBUG databases unless forced."""
    if Config.SEED_DEMO_DATA is not None and str(Config.SEED_DEMO_DATA).strip() != "":
        return str(Config.SEED_DEMO_DATA).strip().lower() in ("true", "1", "yes")
    return bool(mongo.is_mock or Config.DEBUG)


_generated_demo_password = None


def _demo_password() -> str:
    """
    Password of the demo accounts: DEMO_PASSWORD, else one random password per process,
    written once to the server log. Never hard-coded: this repository is public.
    """
    global _generated_demo_password
    if Config.DEMO_PASSWORD:
        return Config.DEMO_PASSWORD
    if _generated_demo_password is None:
        _generated_demo_password = "D" + secrets.token_urlsafe(12) + "a1!"
        logging.getLogger(__name__).warning(
            "Demo accounts were created with password %s (set DEMO_PASSWORD to choose one).",
            _generated_demo_password,
        )
    return _generated_demo_password


def _seed_demo_accounts(db, now_utc):
    # Active Mess Representative for Room 206
    rep_email = "rep206@gbh.local"
    if not db.users.find_one({"email": rep_email}):
        db.users.insert_one({
            "email": rep_email,
            "password_hash": hash_password(_demo_password()),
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
            "password_hash": hash_password(_demo_password()),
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
            "account_status": "active"
        },
        {
            "student_id": "GBH-2026-002",
            "name": "Rohan Verma",
            "email": "rohan.verma@gbh.local",
            "mobile": "9812345672",
            "hostel_room_number": 206,
            "joining_date": "2026-01-10",
            "monthly_rent": to_decimal128("3500.00"),
            "account_status": "active"
        },
        {
            "student_id": "GBH-2026-003",
            "name": "Karthik Nair",
            "email": "karthik.nair@gbh.local",
            "mobile": "9812345673",
            "hostel_room_number": 102,
            "joining_date": "2026-02-01",
            "monthly_rent": to_decimal128("3200.00"),
            "account_status": "active"
        },
        {
            "student_id": "GBH-2026-004",
            "name": "Vikram Patel",
            "email": "vikram.patel@gbh.local",
            "mobile": "9812345674",
            "hostel_room_number": 305,
            "joining_date": "2026-02-15",
            "monthly_rent": to_decimal128("3200.00"),
            "account_status": "active"
        },
        {
            "student_id": "GBH-2026-005",
            "name": "Demo Student Five",
            "email": "demo.student5@gbh.local",
            "mobile": "9812345675",
            "hostel_room_number": 206,
            "joining_date": "2026-11-01",
            "monthly_rent": to_decimal128("3500.00"),
            "account_status": "active"
        }
    ]

    for s in seed_students:
        s_email = s["email"]
        if not db.students.find_one({"student_id": s["student_id"]}):
            doc = s.copy()
            pwd = _demo_password()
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

def _seed_sample_expenses(db, now_utc):
    """Sample expenses from the official GBH bill document (brand-new installations only)."""
    if db.monthly_expenses.count_documents({}) == 0:
        sample_expenses = [
            # October 2026
            {"category": "Vegetables and coconut", "amount": to_decimal128("29477.00"), "description": "Weekly vegetable supplies", "billing_period": "2026-10", "expense_date": "2026-10-15", "room_number": 204},
            {"category": "Provisions", "amount": to_decimal128("75166.00"), "description": "Rice, grains, pulses, spices", "billing_period": "2026-10", "expense_date": "2026-10-10", "room_number": 204},
            {"category": "Milk", "amount": to_decimal128("28674.00"), "description": "Daily dairy supply (531 ltr)", "billing_period": "2026-10", "expense_date": "2026-10-31", "room_number": 204},
            {"category": "Gas cylinders", "amount": to_decimal128("21874.00"), "description": "Commercial kitchen cylinders", "billing_period": "2026-10", "expense_date": "2026-10-05", "room_number": 204},
            {"category": "Cook salary", "amount": to_decimal128("24000.00"), "description": "Monthly head cook wages", "billing_period": "2026-10", "expense_date": "2026-10-30", "room_number": 204},
            {"category": "Additional cook salary", "amount": to_decimal128("2000.00"), "description": "Festival/substitute cook wages", "billing_period": "2026-10", "expense_date": "2026-10-30", "room_number": 204},
            {"category": "Sweeper salary", "amount": to_decimal128("10483.00"), "description": "Mess cleaning staff salary", "billing_period": "2026-10", "expense_date": "2026-10-30", "room_number": 204},
            {"category": "Electricity", "amount": to_decimal128("22997.00"), "description": "Mesco power utility bill", "billing_period": "2026-10", "expense_date": "2026-10-20", "room_number": 204},
            {"category": "Paper bill", "amount": to_decimal128("180.00"), "description": "Monthly newspapers", "billing_period": "2026-10", "expense_date": "2026-10-30", "room_number": 204},
            {"category": "Cleaning accessories", "amount": to_decimal128("1000.00"), "description": "Detergents and sanitizers", "billing_period": "2026-10", "expense_date": "2026-10-12", "room_number": 204},
            {"category": "Other", "amount": to_decimal128("4404.00"), "description": "Waste disposal and miscellaneous", "billing_period": "2026-10", "expense_date": "2026-10-28", "room_number": 204},

            # November 2026 (Active)
            {"category": "Vegetables and coconut", "amount": to_decimal128("28500.00"), "description": "Vegetables, coconut, and greens", "billing_period": "2026-11", "expense_date": "2026-11-15", "room_number": 206},
            {"category": "Provisions", "amount": to_decimal128("72400.00"), "description": "Rice, dal, oil, groceries", "billing_period": "2026-11", "expense_date": "2026-11-10", "room_number": 206},
            {"category": "Milk", "amount": to_decimal128("26800.00"), "description": "Monthly milk supply", "billing_period": "2026-11", "expense_date": "2026-11-28", "room_number": 206},
            {"category": "Gas cylinders", "amount": to_decimal128("20000.00"), "description": "Refills (HP Gas)", "billing_period": "2026-11", "expense_date": "2026-11-08", "room_number": 206},
            {"category": "Cook salary", "amount": to_decimal128("24000.00"), "description": "Head cook remuneration", "billing_period": "2026-11", "expense_date": "2026-11-29", "room_number": 206},
            {"category": "Additional cook salary", "amount": to_decimal128("2000.00"), "description": "Assistant cook allowance", "billing_period": "2026-11", "expense_date": "2026-11-29", "room_number": 206},
            {"category": "Sweeper salary", "amount": to_decimal128("12000.00"), "description": "Kitchen sanitation staff", "billing_period": "2026-11", "expense_date": "2026-11-29", "room_number": 206},
            {"category": "Electricity", "amount": to_decimal128("21500.00"), "description": "Hostel electricity bill", "billing_period": "2026-11", "expense_date": "2026-11-20", "room_number": 206},
            {"category": "Paper bill", "amount": to_decimal128("180.00"), "description": "News daily subscription", "billing_period": "2026-11", "expense_date": "2026-11-29", "room_number": 206},
            {"category": "Cleaning accessories", "amount": to_decimal128("1000.00"), "description": "Soaps and brooms", "billing_period": "2026-11", "expense_date": "2026-11-14", "room_number": 206},
            {"category": "Waste disposal", "amount": to_decimal128("1000.00"), "description": "Municipal waste disposal", "billing_period": "2026-11", "expense_date": "2026-11-29", "room_number": 206},
            {"category": "Other", "amount": to_decimal128("3500.00"), "description": "Kitchen maintenance and repairs", "billing_period": "2026-11", "expense_date": "2026-11-25", "room_number": 206},
        ]
        for se in sample_expenses:
            se["created_by"] = "admin@gbh.local"
            se["created_at"] = now_utc
            se["updated_at"] = now_utc
            db.monthly_expenses.insert_one(se)
