import calendar
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from app.extensions import mongo
from app.common.decimal_util import to_decimal
from app.common.timezone import get_current_billing_period, get_now_local, get_period_bounds, parse_date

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

def _parse_optional_date(value):
    try:
        return parse_date(str(value)[:10]) if value else None
    except ValueError:
        return None

def residency_window(student: dict, start, end):
    """
    First and last day the student lived in the hostel within [start, end], counting both
    the joining day and the leaving day as present. None if they were not a resident then.
    """
    first, last = start, end
    joined = _parse_optional_date(student.get("joining_date"))
    vacated = _parse_optional_date(student.get("vacated_on"))
    if joined and joined > first:
        first = joined
    if vacated and vacated < last:
        last = vacated
    return (first, last) if first <= last else None

def absence_days_in_window(reduction: dict, start, end, period: str) -> int:
    """
    Days of an approved absence inside [start, end]. An absence counts the days between the
    travel dates (exclusive of both) and may span several months: each month's bill only
    counts its own days.
    """
    from_d = _parse_optional_date(reduction.get("from_date"))
    to_d = _parse_optional_date(reduction.get("to_date"))
    if not from_d or not to_d:
        # Legacy records without dates: use the stored day count for their own period
        return int(reduction.get("total_days", 0)) if reduction.get("billing_period") == period else 0
    first = max(from_d + timedelta(days=1), start)
    last = min(to_d - timedelta(days=1), end)
    return max(0, (last - first).days + 1)

def is_billable_in_period(student: dict, start, end) -> bool:
    """Residents of the period. Students who left are still billed for the month they left."""
    if not student.get("vacated_on") and student.get("account_status") == "inactive":
        return False
    return residency_window(student, start, end) is not None

def _approved_reductions_touching(period: str, start, end, student_ids=None) -> list:
    query = {
        "status": "approved",
        "$or": [
            # Absences whose dates overlap the period (they may span several months)
            {"from_date": {"$lte": end.isoformat()}, "to_date": {"$gte": start.isoformat()}},
            # Legacy records without dates
            {"from_date": {"$in": [None, ""]}, "billing_period": period},
        ]
    }
    if student_ids is not None:
        query["student_id"] = {"$in": student_ids}
    return list(mongo.db.reductions.find(query))

def student_month_days(student: dict, period: str, reductions: list = None) -> dict:
    """Resident days, approved absence days and days present of one student for a period."""
    start, end = get_period_bounds(period)
    window = residency_window(student, start, end)
    if not window:
        return {"resident_days": 0, "absence_days": 0, "days_present": 0}
    if reductions is None:
        reductions = _approved_reductions_touching(period, start, end, [student.get("student_id")])
    resident_days = (window[1] - window[0]).days + 1
    absence = sum(absence_days_in_window(r, window[0], window[1], period)
                  for r in reductions if r.get("student_id") == student.get("student_id"))
    absence = min(absence, resident_days)
    return {"resident_days": resident_days, "absence_days": absence, "days_present": resident_days - absence}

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

    # 2. Students who lived in the hostel during the period: joined on/before its last day
    #    and not left before its first day. A student who leaves mid-month is still billed
    #    for that month (and dropped from the next), even after their account is deactivated.
    period_start, period_end = get_period_bounds(period)
    students = [
        s for s in mongo.db.students.find().sort([("hostel_room_number", 1), ("name", 1)])
        if is_billable_in_period(s, period_start, period_end)
    ]

    # 3. Approved absences overlapping the period (absences may span months)
    reductions = _approved_reductions_touching(period, period_start, period_end,
                                               [s.get("student_id") for s in students])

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
        month_days = student_month_days(s, period, reductions)
        red_days = month_days["absence_days"]
        days_present = month_days["days_present"]
        total_student_days += days_present

        # Rent on a month's bill is NEXT month's rent, paid in advance: a student who leaves
        # during this month pays none. Otherwise: per-student rent (e.g. 0 for mess-only
        # members) > room's configured rent > Room 301 (Rs 2000) > standard (Rs 1200).
        room_no = str(s.get("hostel_room_number", "")).strip()
        custom_student_rent = s.get("monthly_rent")
        vacated = _parse_optional_date(s.get("vacated_on"))

        if vacated and vacated <= period_end:
            room_rent = Decimal("0.00")
        elif custom_student_rent is not None:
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
            "resident_days": month_days["resident_days"],
            "reduction_days": red_days,
            "days_present": days_present,
            "vacated_on": s.get("vacated_on"),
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
    sum_mess_bills = Decimal("0.00")        # whole-rupee bills students actually pay
    sum_mess_unrounded = Decimal("0.00")    # what the official sheet's total row shows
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
        sum_mess_unrounded += food_dec + common_dec
        sum_rent_bills += Decimal(str(rec["room_rent"]))
        sum_grand_payable += Decimal(str(total_payable))

    # Format category breakdowns to float
    food_cat_dict = {k: float(v) for k, v in food_category_breakdown.items()}
    common_cat_dict = {k: float(v) for k, v in common_category_breakdown.items()}

    # Totals. The official sheet's total row adds the unrounded bills (which equals the month's
    # expenses); students pay whole-rupee bills, so the amount collected differs slightly.
    actual_mess_expenses = float(grand_total_expenses)
    reconciled_bills_total = float(sum_mess_bills)
    sheet_mess_total = sum_mess_unrounded.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sheet_grand_total = sheet_mess_total + sum_rent_bills
    rounding_difference = round(reconciled_bills_total - float(sheet_mess_total), 2)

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
            "sheet_mess_total": float(sheet_mess_total),
            "sheet_grand_total": float(sheet_grand_total),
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


# ---------------------------------------------------------------------------
# Frozen (sent) bills: once a month's bills are dispatched to students, that month's split is
# stored and served as-is, so later student / room / rent changes never alter a sent bill.

def is_period_frozen(period: str) -> bool:
    return mongo.db.bill_snapshots.find_one({"period": period}, {"_id": 1}) is not None

def get_bill_split(period: str) -> dict:
    """The frozen split for a sent month, otherwise a live calculation."""
    snapshot = mongo.db.bill_snapshots.find_one({"period": period})
    if snapshot:
        data = dict(snapshot["data"])
        data.update({"frozen": True, "frozen_at": snapshot.get("frozen_at"), "frozen_by": snapshot.get("frozen_by")})
        return data
    data = calculate_monthly_bill_split(period)
    data["frozen"] = False
    return data

def freeze_bill_split(period: str, actor: str) -> dict:
    """Freeze the month's split (idempotent) and return the frozen version."""
    if not is_period_frozen(period):
        # Upsert: a double-clicked "Send" can't store two different snapshots for one month
        mongo.db.bill_snapshots.update_one(
            {"period": period},
            {"$setOnInsert": {
                "period": period,
                "data": calculate_monthly_bill_split(period),
                "frozen_at": datetime.now(timezone.utc),
                "frozen_by": actor
            }},
            upsert=True
        )
    return get_bill_split(period)

def months_with_absence_days(from_date_str: str, to_date_str: str) -> list:
    """'YYYY-MM' months containing at least one day between the two travel dates."""
    from_d = _parse_optional_date(from_date_str)
    to_d = _parse_optional_date(to_date_str)
    if not from_d or not to_d:
        return []
    first, last = from_d + timedelta(days=1), to_d - timedelta(days=1)
    if first > last:
        return []
    months = []
    y, m = first.year, first.month
    while (y, m) <= (last.year, last.month):
        months.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months

def frozen_months_for_absence(from_date_str: str, to_date_str: str) -> list:
    """Months touched by an absence whose bills were already sent (and are frozen)."""
    months = months_with_absence_days(from_date_str, to_date_str)
    if not months:
        return []
    frozen = {s["period"] for s in mongo.db.bill_snapshots.find({"period": {"$in": months}}, {"period": 1})}
    return [m for m in months if m in frozen]
