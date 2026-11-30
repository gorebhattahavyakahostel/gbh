import calendar
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from app.extensions import mongo
from app.common.decimal_util import to_decimal
from app.common.timezone import get_current_billing_period, get_now_local

FOOD_KEYWORDS = ["vegetable", "coconut", "provision", "milk"]

def is_food_category(category_name: str) -> bool:
    """Check if an expense category falls into Group A (Food Cost)."""
    if not category_name:
        return False
    cat_lower = str(category_name).lower().strip()
    return any(keyword in cat_lower for keyword in FOOD_KEYWORDS)

def get_days_in_month(period_str: str) -> int:
    """Get the number of days in the period 'YYYY-MM'."""
    try:
        parts = period_str.strip().split("-")
        year = int(parts[0])
        month = int(parts[1])
        return calendar.monthrange(year, month)[1]
    except Exception:
        now = get_now_local()
        return calendar.monthrange(now.year, now.month)[1]

def calculate_monthly_bill_split(period: str = None) -> dict:
    """
    Calculate full monthly bill split for all students based on the official GBH formula:
    
    1. Days Present: Days in Month - Approved Reduction Days
    2. Food Cost: Vegetables & Coconut + Provisions + Milk
    3. M.P.D (Mess Per Day): Total Food Cost / Total Student-Days
    4. Common Charge: Total Common Cost / Number of Students (Equal share)
    5. Mess Bill: Round((Days Present * M.P.D) + Common Charge, 0)
    6. Room Rent: ₹1,200 (₹2,000 for Room 301)
    7. Total Payable: Mess Bill + Room Rent
    """
    if not period:
        period = get_current_billing_period()

    days_in_month = get_days_in_month(period)

    # 1. Fetch expenses for the period
    expenses = list(mongo.db.monthly_expenses.find({"billing_period": period}))
    
    total_food_cost = Decimal("0.00")
    total_common_cost = Decimal("0.00")
    
    food_category_breakdown = {}
    common_category_breakdown = {}

    for exp in expenses:
        cat = exp.get("category", "Other")
        amt = to_decimal(exp.get("amount", 0))
        
        if is_food_category(cat):
            total_food_cost += amt
            food_category_breakdown[cat] = food_category_breakdown.get(cat, Decimal("0.00")) + amt
        else:
            total_common_cost += amt
            common_category_breakdown[cat] = common_category_breakdown.get(cat, Decimal("0.00")) + amt

    grand_total_expenses = total_food_cost + total_common_cost

    # 2. Fetch active students
    students = list(mongo.db.students.find(
        {"account_status": {"$ne": "inactive"}}
    ).sort([("hostel_room_number", 1), ("name", 1)]))


    # 3. Fetch approved reductions for the period
    reductions = list(mongo.db.reductions.find({
        "billing_period": period,
        "status": "approved"
    }))
    
    reduction_days_map = {}
    for r in reductions:
        s_id = r.get("student_id")
        reduction_days_map[s_id] = reduction_days_map.get(s_id, 0) + int(r.get("total_days", 0))

    # 4. Calculate student-days
    student_records = []
    total_student_days = 0

    # Pre-fetch rooms to get any custom room rent configured by Admin
    rooms_map = {}
    for r in mongo.db.rooms.find({}, {"room_number": 1, "monthly_rent": 1}):
        r_no = str(r.get("room_number", "")).strip()
        if r.get("monthly_rent") is not None:
            rooms_map[r_no] = to_decimal(r.get("monthly_rent"))

    for idx, s in enumerate(students, 1):
        s_id = s.get("student_id")
        red_days = reduction_days_map.get(s_id, 0)
        days_present = max(0, days_in_month - red_days)
        total_student_days += days_present
        
        # Room Rent rule: Admin custom rent > Room config > Room 301 (₹2000) > standard default (₹1200)
        room_no = str(s.get("hostel_room_number", "")).strip()
        custom_student_rent = s.get("monthly_rent")
        
        if custom_student_rent is not None:
            room_rent = to_decimal(custom_student_rent)
        elif room_no in rooms_map:
            room_rent = rooms_map[room_no]
        elif room_no == "301":
            room_rent = Decimal("2000.00")
        else:
            room_rent = Decimal("1200.00")

        student_records.append({
            "sn": idx,
            "student_id": s_id,
            "name": s.get("name", "Student"),
            "email": s.get("email", ""),
            "mobile": s.get("mobile", ""),
            "hostel_room_number": room_no,
            "days_in_month": days_in_month,
            "reduction_days": red_days,
            "days_present": days_present,
            "room_rent": float(room_rent),
        })

    num_students = len(student_records)

    # 5. Calculate Rates (M.P.D and Common Charge) with exact decimal arithmetic
    if total_student_days > 0:
        mpd_dec = total_food_cost / Decimal(total_student_days)
    else:
        mpd_dec = Decimal("0")

    if num_students > 0:
        common_dec = total_common_cost / Decimal(num_students)
    else:
        common_dec = Decimal("0")

    mpd = float(mpd_dec.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    common_charge = float(common_dec.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))

    # 6. Compute each student's bill
    sum_mess_bills = Decimal("0.00")
    sum_rent_bills = Decimal("0.00")
    sum_grand_payable = Decimal("0.00")

    for rec in student_records:
        days_p = rec["days_present"]
        food_dec = Decimal(days_p) * mpd_dec
        food_share = float(food_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        common_share = float(common_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        # Whole-rupee rounding, half up. Python's round() rounds halves to even, so bills
        # ending in .50 went down or up depending on the rupee (1234.50 -> 1234, 1235.50 -> 1236).
        mess_bill = int((food_dec + common_dec).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        total_payable = mess_bill + rec["room_rent"]

        rec["mpd"] = round(mpd, 2)
        rec["common_charge"] = round(common_charge, 2)
        rec["food_cost"] = food_share
        rec["common_cost"] = common_share
        rec["mess_bill"] = int(mess_bill)
        rec["total_payable"] = float(total_payable)

        sum_mess_bills += Decimal(str(mess_bill))
        sum_rent_bills += Decimal(str(rec["room_rent"]))
        sum_grand_payable += Decimal(str(total_payable))

    # Format category breakdowns to float
    food_cat_dict = {k: float(v) for k, v in food_category_breakdown.items()}
    common_cat_dict = {k: float(v) for k, v in common_category_breakdown.items()}

    # Calculate reconciliation difference
    actual_mess_expenses = float(grand_total_expenses)
    reconciled_bills_total = float(sum_mess_bills)
    rounding_difference = round(reconciled_bills_total - actual_mess_expenses, 2)

    # Payment rules: Due 10th of next month
    curr_dt = datetime.strptime(period, "%Y-%m")
    if curr_dt.month == 12:
        next_year, next_month = curr_dt.year + 1, 1
    else:
        next_year, next_month = curr_dt.year, curr_dt.month + 1
    due_date_str = f"{next_year}-{next_month:02d}-10"

    return {
        "period": period,
        "days_in_month": days_in_month,
        "student_count": num_students,
        "total_student_days": total_student_days,
        "summary": {
            "total_food_cost": float(total_food_cost),
            "total_common_cost": float(total_common_cost),
            "grand_total_expenses": actual_mess_expenses,
            "mpd": round(mpd, 2),
            "common_charge": round(common_charge, 2),
            "sum_mess_bills": reconciled_bills_total,
            "sum_rent_bills": float(sum_rent_bills),
            "grand_total_payable": float(sum_grand_payable),
            "rounding_difference": rounding_difference,
            "is_balanced": abs(rounding_difference) <= max(10, num_students), # normal rounding variance
        },
        "food_category_breakdown": food_cat_dict,
        "common_category_breakdown": common_cat_dict,
        "payment_rules": {
            "due_date": due_date_str,
            "due_date_formatted": f"10th {datetime(next_year, next_month, 1).strftime('%B %Y')}",
            "payable_to": "R S Hegde (Cash)",
            "fine_period_1": "₹10 per day from 11th to 15th",
            "fine_period_2": "₹20 per day after 15th"
        },
        "students": student_records
    }
