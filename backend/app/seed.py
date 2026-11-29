from datetime import datetime, timezone
from app.extensions import mongo
from app.common.security import hash_password
from app.common.timezone import get_current_billing_period
from app.common.decimal_util import to_decimal128

ALL_ROOM_NUMBERS = [
    102, 103, 104, 105, 106, 107,
    202, 203, 204, 205, 206, 207,
    301, 302, 303, 304, 305, 306, 307
]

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
    """Seed initial rooms, admin, active room rep, students, and settings."""
    db = mongo.db
    init_indexes()
    
    current_period = get_current_billing_period()
    now_utc = datetime.now(timezone.utc)

    # 1. System Settings
    if not db.settings.find_one({"key": "system_config"}):
        db.settings.insert_one({
            "key": "system_config",
            "hostel_name": "Govt Boys Hostel (GBH)",
            "institution_name": "Premier Engineering Institution",
            "contact_email": "warden@gbh.local",
            "contact_phone": "9876543210",
            "min_reduction_days": 4,
            "report_window_days_before_end": 3,
            "expense_categories": DEFAULT_EXPENSE_CATEGORIES,
            "updated_at": now_utc
        })

    # 2. Seed all 19 rooms
    # Room 206 is initially active for current billing period
    active_room_no = 206
    for r_num in ALL_ROOM_NUMBERS:
        floor = int(str(r_num)[0])
        is_active = (r_num == active_room_no)
        db.rooms.update_one(
            {"room_number": r_num},
            {"$set": {
                "room_number": r_num,
                "floor": floor,
                "status": "active" if is_active else "inactive",
                "is_current_active": is_active,
                "active_billing_period": current_period if is_active else None,
                "activation_date": now_utc if is_active else None,
                "updated_at": now_utc
            },
            "$setOnInsert": {
                "created_at": now_utc
            }},
            upsert=True
        )

    # 3. Seed Admin user
    admin_email = "admin@gbh.local"
    if not db.users.find_one({"email": admin_email}):
        db.users.insert_one({
            "email": admin_email,
            "password_hash": hash_password("Admin@GBH2026!"),
            "role": "admin",
            "name": "Hostel Warden (Admin)",
            "is_active": True,
            "created_at": now_utc,
            "updated_at": now_utc
        })

    # 4. Seed Active Mess Representative for Room 206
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

    # 5. Seed Inactive Mess Representative for Room 205 (for testing inactive blocking)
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

    # 6. Seed Students (including students residing in Room 206 for 2-student OTP verification!)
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
        },
        {
            "student_id": "GBH-2026-005",
            "name": "A S Shridatta Aigal",
            "email": "shriaigal@gmail.com",
            "mobile": "6363352453",
            "hostel_room_number": 206,
            "joining_date": "2026-11-01",
            "monthly_rent": to_decimal128("3500.00"),
            "account_status": "active",
            "password": "Student@GBH2026!"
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

    # 7. Seed active billing period
    if not db.billing_periods.find_one({"period": current_period}):
        db.billing_periods.insert_one({
            "period": current_period,
            "active_room": active_room_no,
            "status": "active",
            "started_at": now_utc,
            "created_at": now_utc
        })

    # 8. Seed sample expenses from official GBH bill document if empty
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
