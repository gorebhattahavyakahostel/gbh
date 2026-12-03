from app.config import Config
"""
The hostel's real billing rules, checked against the official October 2026 mess bill.

- Mess bill = days present x M.P.D + an equal common charge, rounded to whole rupees.
- Joining and leaving days both count as present; a student who leaves is billed for that
  month (food + common charges, no rent) and drops off the next month's bill.
- Rent on a month's bill is the NEXT month's rent, paid in advance.
- Absences count the days between the travel dates and may span months; each month's bill
  only counts its own days.
- The sheet's total row adds the unrounded bills (= the month's expenses).
- Once bills are sent the month is frozen until the Admin reopens it.

Names are not used: rows are identified by room and position only.
"""
from datetime import date, timedelta

import mongomock
import pytest

from app.bills.service import calculate_monthly_bill_split, student_month_days
from app.common.decimal_util import to_decimal128
from app.common.timezone import get_current_billing_period
from app.extensions import mongo
from app.seed import seed_database

ADMIN = ("admin@gbh.local", Config.DEMO_PASSWORD)
REP206 = ("rep206@gbh.local", Config.DEMO_PASSWORD)
AARAV = ("aarav.sharma@gbh.local", Config.DEMO_PASSWORD)

# (room, days present, mess bill, rent) exactly as on the official October 2026 sheet, plus
# how the student's month went. Regular students with fewer than 31 days had an absence.
LEFT_INACTIVE, LEFT, JOINED, MESS_ONLY, AWAY_SINCE_AUG, AWAY_SINCE_SEP = (
    "left_inactive", "left", "joined", "mess_only", "away_since_aug", "away_since_sep")
OCTOBER_2026 = [
    (102, 31, 3293, 1200, None), (102, 31, 3293, 1200, None), (102, 31, 3293, 1200, None), (102, 26, 2949, 1200, None),
    (103, 31, 3293, 1200, None), (103, 20, 2536, 1200, None), (103, 31, 3293, 1200, None), (103, 27, 3017, 1200, None),
    (104, 31, 3293, 1200, None), (104, 25, 2880, 1200, None), (104, 31, 3293, 1200, None), (104, 31, 3293, 1200, None),
    (105, 31, 3293, 1200, None), (105, 31, 3293, 1200, None), (105, 12, 1985, 1200, None), (105, 22, 2673, 1200, None),
    (106, 25, 2880, 1200, None), (106, 31, 3293, 1200, None), (106, 31, 3293, 1200, None), (106, 23, 2742, 1200, None),
    (107, 26, 2949, 1200, None), (107, 26, 2949, 1200, None), (107, 22, 2673, 1200, None), (107, 11, 1916, 1200, None),
    (202, 31, 3293, 1200, None), (202, 31, 3293, 1200, None), (202, 19, 2467, 1200, None), (202, 31, 3293, 1200, None),
    (203, 17, 2329, 1200, None), (203, 31, 3293, 1200, None), (203, 31, 3293, 1200, None), (203, 26, 2949, 1200, None),
    (204, 22, 2673, 1200, None), (204, 31, 3293, 1200, None), (204, 26, 2949, 1200, None),
    (205, 31, 3293, 1200, None), (205, 14, 2123, 1200, None), (205, 31, 3293, 1200, None), (205, 27, 3017, 1200, None),
    (206, 31, 3293, 1200, None), (206, 31, 3293, 1200, None), (206, 24, 2811, 1200, None), (206, 26, 2949, 1200, None),
    (207, 31, 3293, 1200, None), (207, 31, 3293, 1200, None), (207, 31, 3293, 1200, None), (207, 31, 3293, 1200, None),
    (301, 27, 3017, 2000, None), (301, 31, 3293, 2000, None),
    (302, 31, 3293, 1200, None), (302, 31, 3293, 1200, None), (302, 18, 2398, 1200, None), (302, 31, 3293, 1200, None),
    (303, 0, 1159, 1200, AWAY_SINCE_AUG), (303, 0, 1159, 1200, AWAY_SINCE_SEP), (303, 31, 3293, 1200, None),
    (303, 11, 1916, 0, LEFT_INACTIVE), (303, 6, 1572, 1200, JOINED),
    (304, 22, 2673, 1200, None), (304, 31, 3293, 1200, None), (304, 31, 3293, 1200, None), (304, 31, 3293, 1200, None),
    (305, 27, 3017, 1200, None), (305, 22, 2673, 1200, None), (305, 18, 2398, 0, LEFT), (305, 26, 2949, 1200, None),
    (306, 31, 3293, 1200, None), (306, 26, 2949, 1200, None), (306, 31, 3293, 1200, None), (306, 31, 3293, 1200, None),
    (307, 31, 3293, 1200, None), (307, 26, 2949, 1200, None), (307, 22, 2673, 1200, None), (307, 31, 3293, 1200, None),
    (307, 11, 1916, 0, MESS_ONLY),
]
OCTOBER_2026_EXPENSES = {
    "Vegetables and coconut": "29477", "Provisions": "75166", "Milk": "28674",
    "Gas cylinders": "21874", "Cook salary": "24000", "Additional cook salary": "2000",
    "Sweeper salary": "10483", "Electricity": "22997", "Paper bill": "180",
    "Waste disposal": "1000", "Other": "4404",
}


def _absence(sid, from_d, to_d, status="approved"):
    return {"student_id": sid, "from_date": from_d.isoformat(), "to_date": to_d.isoformat(),
            "billing_period": (from_d + timedelta(days=1)).strftime("%Y-%m"), "status": status,
            "total_days": max(0, (to_d - from_d).days - 1)}


@pytest.fixture
def october_db(app):
    """The October 2026 hostel as it really was, in its own in-memory database."""
    saved = (mongo._client, mongo._db)
    mongo._client = mongomock.MongoClient()
    mongo._db = mongo._client["gbh_october_2026"]
    db = mongo.db
    for i, (room, days, _bill, _rent, kind) in enumerate(OCTOBER_2026, 1):
        sid = f"OCT-{i:03d}"
        student = {"student_id": sid, "name": f"Resident {i:02d}", "email": f"{sid.lower()}@gbh.local",
                   "hostel_room_number": room, "joining_date": "2026-06-01", "account_status": "active",
                   "monthly_rent": None}
        if kind == LEFT_INACTIVE:     # left on 11 Oct (both days count), account deactivated since
            student.update(vacated_on="2026-10-11", account_status="inactive", monthly_rent=to_decimal128("1200"))
        elif kind == LEFT:            # left on 18 Oct
            student["vacated_on"] = "2026-10-18"
        elif kind == JOINED:          # joined on 26 Oct: 26..31 = 6 days
            student["joining_date"] = "2026-10-26"
        elif kind == MESS_ONLY:       # mess-only member: custom rent of Rs 0, away 12 Oct - 31 Oct
            student["monthly_rent"] = to_decimal128("0")
            db.reductions.insert_one(_absence(sid, date(2026, 10, 11), date(2026, 11, 1)))
        elif kind == AWAY_SINCE_AUG:  # away for all of September and October
            db.reductions.insert_one(_absence(sid, date(2026, 8, 31), date(2026, 11, 1)))
        elif kind == AWAY_SINCE_SEP:  # travelled on 30 Sep, back on 1 Nov
            db.reductions.insert_one(_absence(sid, date(2026, 9, 30), date(2026, 11, 1)))
        elif days < 31:               # a normal absence inside October
            away = 31 - days
            db.reductions.insert_one(_absence(sid, date(2026, 10, 2), date(2026, 10, 3 + away)))
        db.students.insert_one(student)

    # Noise that must not change October's bill
    db.students.insert_many([
        {"student_id": "OCT-LEFT-SEP", "name": "Left in September", "hostel_room_number": 104,
         "joining_date": "2026-06-01", "vacated_on": "2026-09-20", "account_status": "inactive"},
        {"student_id": "OCT-JOINS-NOV", "name": "Joins in November", "hostel_room_number": 104,
         "joining_date": "2026-11-03", "account_status": "pending_activation"},
        {"student_id": "OCT-DEACTIVATED", "name": "Deactivated long ago", "hostel_room_number": 104,
         "joining_date": "2026-01-01", "account_status": "inactive"},
    ])
    db.reductions.insert_many([
        _absence("OCT-001", date(2026, 9, 5), date(2026, 9, 15)),                # September only
        _absence("OCT-002", date(2026, 10, 5), date(2026, 10, 20), "rejected"),  # not approved
        _absence("OCT-003", date(2026, 10, 5), date(2026, 10, 20), "pending"),
    ])
    for category, amount in OCTOBER_2026_EXPENSES.items():
        db.monthly_expenses.insert_one({"billing_period": "2026-10", "category": category,
                                        "amount": to_decimal128(amount), "room_number": 204})
    yield db
    mongo._client, mongo._db = saved


def test_october_2026_bill_matches_the_official_sheet(october_db):
    split = calculate_monthly_bill_split("2026-10")
    summary = split["summary"]

    assert split["student_count"] == 75
    assert split["total_student_days"] == 1937
    assert f"{summary['mpd']:.2f}" == "68.83"
    assert f"{summary['common_charge']:.2f}" == "1159.17"

    rows = {r["student_id"]: r for r in split["students"]}
    assert set(rows) == {f"OCT-{i:03d}" for i in range(1, 76)}
    for i, (room, days, bill, rent, kind) in enumerate(OCTOBER_2026, 1):
        row = rows[f"OCT-{i:03d}"]
        assert (str(row["hostel_room_number"]), row["days_present"], row["mess_bill"], row["room_rent"]) == \
            (str(room), days, bill, rent), f"row {i} ({kind or 'regular'})"
        assert row["total_payable"] == bill + rent

    # The sheet's totals: unrounded bills (= expenses) + advance rent
    assert summary["grand_total_expenses"] == 220255
    assert summary["sheet_mess_total"] == 220255
    assert summary["sum_rent_bills"] == 88000
    assert summary["sheet_grand_total"] == 308255
    # Students pay whole rupees, so slightly more is collected than the sheet total
    assert summary["sum_mess_bills"] == 220261
    assert summary["grand_total_payable"] == 308261


def test_leavers_drop_off_and_absences_continue_into_the_next_month(october_db):
    october_db.monthly_expenses.insert_one({"billing_period": "2026-11", "category": "Provisions",
                                            "amount": to_decimal128("60000"), "room_number": 204})
    rows = {r["student_id"]: r for r in calculate_monthly_bill_split("2026-11")["students"]}
    kinds = {f"OCT-{i:03d}": kind for i, (*_, kind) in enumerate(OCTOBER_2026, 1)}

    for sid, kind in kinds.items():
        if kind in (LEFT, LEFT_INACTIVE):
            assert sid not in rows, "students who left in October are not on November's bill"
        else:
            # Absences that ended with travel back on 1 Nov leave November untouched
            assert rows[sid]["days_present"] == 30, (sid, kind)
    assert rows["OCT-JOINS-NOV"]["days_present"] == 28    # joined on 3 Nov
    assert "OCT-LEFT-SEP" not in rows and "OCT-DEACTIVATED" not in rows
    assert len(rows) == 75 - 2 + 1


def test_september_counts_only_septembers_days(october_db):
    kinds = {kind: f"OCT-{i:03d}" for i, (*_, kind) in enumerate(OCTOBER_2026, 1) if kind}
    students = {s["student_id"]: s for s in october_db.students.find()}

    away_all = student_month_days(students[kinds[AWAY_SINCE_AUG]], "2026-09")
    assert away_all == {"resident_days": 30, "absence_days": 30, "days_present": 0}
    # Travelled on 30 Sep: the first day away is 1 Oct, so September is untouched
    assert student_month_days(students[kinds[AWAY_SINCE_SEP]], "2026-09")["days_present"] == 30
    # Left on 20 Sep: billed for 1..20 Sep, no advance rent
    assert student_month_days(students["OCT-LEFT-SEP"], "2026-09")["resident_days"] == 20
    september = {r["student_id"]: r for r in calculate_monthly_bill_split("2026-09")["students"]}
    assert september["OCT-LEFT-SEP"]["room_rent"] == 0
    assert kinds[JOINED] not in september


# ------------------------------------------------------------------------- API workflows

@pytest.fixture
def seeded_db(app):
    saved = (mongo._client, mongo._db)
    mongo._client = mongomock.MongoClient()
    mongo._db = mongo._client["gbh_bill_rules_db"]
    seed_database()
    yield mongo.db
    mongo._client, mongo._db = saved


def token_for(client, email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.get_json()
    return res.get_json()["data"]["token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def _period_day(period, day):
    return f"{period}-{day:02d}"


def _shift(period, months):
    year, month = (int(p) for p in period.split("-"))
    index = year * 12 + (month - 1) + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def test_sent_bills_are_frozen_until_the_admin_reopens_the_month(client, seeded_db):
    admin = token_for(client, *ADMIN)
    student = token_for(client, *AARAV)
    period = get_current_billing_period()
    expense = {"expense_date": _period_day(period, 5), "category": "Provisions", "amount": "5000",
               "description": "Rice", "room_number": 206}
    res = client.post("/api/v1/expenses", headers=auth(admin), json=expense)
    assert res.status_code == 201, res.get_json()
    expense_id = seeded_db.monthly_expenses.find_one({"description": "Rice"})["_id"]
    expenses_sent = client.get(f"/api/v1/bills/split?period={period}", headers=auth(admin)) \
        .get_json()["data"]["summary"]["grand_total_expenses"]

    # Bills are sent with the portal locked; sending freezes the month
    assert client.post("/api/v1/reductions/toggle-lock", headers=auth(admin)).get_json()["data"]["is_locked"]
    sent = client.post("/api/v1/bills/send-expenses", headers=auth(admin), json={"period": period})
    assert sent.status_code == 200, sent.get_json()
    assert sent.get_json()["data"]["frozen"] is True
    frozen = client.get(f"/api/v1/bills/split?period={period}", headers=auth(admin)).get_json()["data"]
    assert frozen["frozen"] is True and frozen["summary"]["grand_total_expenses"] == expenses_sent
    assert client.get(f"/api/v1/bills/export.pdf?period={period}", headers=auth(admin)).status_code == 200
    client.post("/api/v1/reductions/toggle-lock", headers=auth(admin))  # unlock again

    # Nothing can change the sent month's figures any more...
    assert client.post("/api/v1/expenses", headers=auth(admin), json=expense).status_code == 409
    assert client.put(f"/api/v1/expenses/{expense_id}", headers=auth(admin),
                      json={"amount": "6000", "reason": "typo"}).status_code == 409
    assert client.delete(f"/api/v1/expenses/{expense_id}", headers=auth(admin),
                         json={"reason": "typo"}).status_code == 409
    absence = {"from_date": _period_day(period, 10), "to_date": _period_day(period, 16), "reason": "Trip"}
    assert client.post("/api/v1/reductions/apply", headers=auth(student), json=absence).status_code == 409
    # ...and the frozen bill keeps the numbers students received even if data changes underneath
    seeded_db.monthly_expenses.insert_one({"billing_period": period, "category": "Milk",
                                           "amount": to_decimal128("700"), "room_number": 206})
    again = client.get(f"/api/v1/bills/split?period={period}", headers=auth(admin)).get_json()["data"]
    assert again["summary"]["grand_total_expenses"] == expenses_sent

    # Only the Admin reopens, and only with a reason
    rep = token_for(client, *REP206)
    assert client.post(f"/api/v1/bills/{period}/reopen", headers=auth(rep), json={"reason": "x"}).status_code == 403
    assert client.post(f"/api/v1/bills/{period}/reopen", headers=auth(admin), json={}).status_code == 400
    reopened = client.post(f"/api/v1/bills/{period}/reopen", headers=auth(admin), json={"reason": "Milk bill missed"})
    assert reopened.status_code == 200
    assert seeded_db.audit_logs.find_one({"action": "BILL_PERIOD_REOPENED", "target_id": period})
    live = client.get(f"/api/v1/bills/split?period={period}", headers=auth(admin)).get_json()["data"]
    assert live["frozen"] is False and live["summary"]["grand_total_expenses"] == expenses_sent + 700
    assert client.post("/api/v1/reductions/apply", headers=auth(student), json=absence).status_code == 201
    assert client.post(f"/api/v1/bills/{period}/reopen", headers=auth(admin),
                       json={"reason": "again"}).status_code == 400


def test_absence_reaching_into_a_sent_month_is_rejected(client, seeded_db):
    student = token_for(client, *AARAV)
    period = get_current_billing_period()
    seeded_db.bill_snapshots.insert_one({"period": _shift(period, 1), "data": {}, "frozen_by": "admin@gbh.local"})
    absence = {"from_date": _period_day(period, 24), "to_date": _period_day(_shift(period, 1), 5), "reason": "Trip"}
    res = client.post("/api/v1/reductions/apply", headers=auth(student), json=absence)
    assert res.status_code == 409 and _shift(period, 1) in res.get_json()["error"]
    # Ending with travel back on the 1st touches no day of the sent month
    absence["to_date"] = _period_day(_shift(period, 1), 1)
    assert client.post("/api/v1/reductions/apply", headers=auth(student), json=absence).status_code == 201


def test_leaving_date_and_room_moves_from_the_admin_edit_form(client, seeded_db):
    admin = token_for(client, *ADMIN)
    period = get_current_billing_period()

    def edit(student_id, **changes):
        return client.put(f"/api/v1/students/{student_id}", headers=auth(admin),
                          json={"remarks": "Admin edit", **changes})

    # A student paying the room's rent moves rooms: the new room's rent applies
    created = client.post("/api/v1/students", headers=auth(admin), json={
        "name": "New Resident", "email": "new.resident@gbh.local", "mobile": "9876500077",
        "hostel_room_number": 104, "joining_date": "2026-01-15"})
    assert created.status_code == 201, created.get_json()
    new_id = created.get_json()["data"]["student_id"]
    assert float(str(seeded_db.students.find_one({"student_id": new_id})["monthly_rent"])) == 1200
    assert edit(new_id, hostel_room_number=301).status_code == 200
    assert float(str(seeded_db.students.find_one({"student_id": new_id})["monthly_rent"])) == 2000

    # A custom rent is kept on a room move
    assert edit("GBH-2026-003", hostel_room_number=301).status_code == 200
    assert float(str(seeded_db.students.find_one({"student_id": "GBH-2026-003"})["monthly_rent"])) == 3200

    # Leaving date: validated, then billed this month without rent and dropped next month
    assert edit("GBH-2026-001", vacated_on="not-a-date").status_code == 400
    assert edit("GBH-2026-001", vacated_on="2025-12-31").status_code == 400   # before joining
    assert edit("GBH-2026-001", vacated_on=_period_day(period, 5)).status_code == 200
    this_month = {r["student_id"]: r for r in calculate_monthly_bill_split(period)["students"]}
    assert this_month["GBH-2026-001"]["resident_days"] == 5
    assert this_month["GBH-2026-001"]["room_rent"] == 0
    assert "GBH-2026-001" not in {r["student_id"] for r in calculate_monthly_bill_split(_shift(period, 1))["students"]}

    # Cleared by mistake-fix: back on the bill with rent
    assert edit("GBH-2026-001", vacated_on="").status_code == 200
    assert seeded_db.students.find_one({"student_id": "GBH-2026-001"}).get("vacated_on") is None
    this_month = {r["student_id"]: r for r in calculate_monthly_bill_split(period)["students"]}
    assert this_month["GBH-2026-001"]["room_rent"] == 3500


def test_room_rent_change_keeps_custom_rents(client, seeded_db):
    admin = token_for(client, *ADMIN)
    seeded_db.students.insert_many([
        {"student_id": "R307-A", "name": "Pays room rent", "hostel_room_number": 307, "email": "r307a@gbh.local",
         "monthly_rent": to_decimal128("1200"), "account_status": "active", "joining_date": "2026-01-01"},
        {"student_id": "R307-B", "name": "Mess only", "hostel_room_number": 307, "email": "r307b@gbh.local",
         "monthly_rent": to_decimal128("0"), "account_status": "active", "joining_date": "2026-01-01"},
    ])
    assert client.put("/api/v1/rooms/307/rent", headers=auth(admin), json={"monthly_rent": 1300}).status_code == 200
    assert float(str(seeded_db.students.find_one({"student_id": "R307-A"})["monthly_rent"])) == 1300
    assert float(str(seeded_db.students.find_one({"student_id": "R307-B"})["monthly_rent"])) == 0


def test_dashboard_days_match_the_bill_for_an_absence_from_last_month(client, seeded_db):
    student = token_for(client, *AARAV)
    period = get_current_billing_period()
    previous = _shift(period, -1)
    year, month = (int(p) for p in previous.split("-"))
    last_of_previous = date(year, month, 1) + timedelta(days=31)
    last_of_previous = last_of_previous.replace(day=1) - timedelta(days=1)
    # Travelled on the 25th of last month, back on the 5th: 1st-4th of this month are away
    seeded_db.reductions.insert_one(_absence("GBH-2026-001", last_of_previous - timedelta(days=5),
                                             date.fromisoformat(_period_day(period, 5))))
    metrics = client.get("/api/v1/students/me/dashboard", headers=auth(student)).get_json()["data"]["metrics"]
    row = {r["student_id"]: r for r in calculate_monthly_bill_split(period)["students"]}["GBH-2026-001"]
    assert metrics["approved_reduction_days"] == row["reduction_days"] == 4
    assert metrics["remaining_billable_days"] == row["days_present"]


def test_student_listing_hides_activation_tokens(client, seeded_db):
    admin = token_for(client, *ADMIN)
    client.post("/api/v1/students", headers=auth(admin), json={
        "name": "Pending Resident", "email": "pending.resident@gbh.local", "mobile": "9876500078",
        "hostel_room_number": 104})
    listing = client.get("/api/v1/students", headers=auth(admin)).get_json()["data"]
    assert listing and all("activation_token" not in s for s in listing)
