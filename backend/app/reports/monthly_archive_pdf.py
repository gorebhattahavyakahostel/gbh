"""
Comprehensive Monthly Institutional Archive PDF Generator (9 Sections).

Reuses ReportLab styling & formatting utilities from `app.reports.generator` and bill calculations
from `app.bills.service` without altering any core calculations or exposing private storage paths.
"""

import io
from datetime import datetime, time as dt_time, timezone
from decimal import Decimal
import pytz
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

from app.extensions import mongo
from app.bills.service import get_bill_split
from app.common.decimal_util import to_decimal, format_inr
from app.common.timezone import LOCAL_TZ, as_utc, get_now_local, get_period_bounds
from app.reports.generator import (
    BORDER_COLOR,
    DARK_SLATE,
    DEFAULT_HOSTEL_NAME,
    LIGHT_BG,
    LIGHT_BORDER,
    ROYAL_BLUE,
    _t,
    create_standard_table_style,
    create_top_banner,
    generate_expenses_pdf,
    get_base_styles,
)


def _fmt_date_in(value) -> str:
    """Format ISO date or UTC/aware datetime cleanly in dd/mm/yyyy (Asia/Kolkata)."""
    if not value:
        return "—"
    if isinstance(value, str):
        raw = value.strip()
        try:
            if len(raw) == 10 and raw[4] == "-":
                return datetime.strptime(raw, "%Y-%m-%d").strftime("%d/%m/%Y")
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return as_utc(dt).astimezone(LOCAL_TZ).strftime("%d/%m/%Y %I:%M %p")
        except Exception:
            return raw
    if isinstance(value, datetime):
        return as_utc(value).astimezone(LOCAL_TZ).strftime("%d/%m/%Y %I:%M %p")
    return str(value)


def _period_utc_window(period: str):
    """Exact start and end UTC datetimes corresponding to the reporting month in Asia/Kolkata."""
    p_start, p_end = get_period_bounds(period)
    local_start = LOCAL_TZ.localize(datetime.combine(p_start, dt_time.min))
    local_end = LOCAL_TZ.localize(datetime.combine(p_end, dt_time(23, 59, 59, 999999)))
    return local_start.astimezone(pytz.utc), local_end.astimezone(pytz.utc), p_start, p_end


def _standard_table_style(has_total_row: bool = False):
    return create_standard_table_style(has_total_row=has_total_row, pad_v=4, pad_h=5)


def _get_hostel_name() -> str:
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("hostel_name"):
        return cfg["hostel_name"]
    return DEFAULT_HOSTEL_NAME


def collect_monthly_report_data(period: str) -> dict:
    """
    Collect all authoritative records strictly scoped to `period` ('YYYY-MM') from MongoDB
    without inventing missing records or exposing private file paths/secrets.
    """
    utc_start, utc_end, p_start, p_end = _period_utc_window(period)
    month_dt = datetime.strptime(period, "%Y-%m")
    month_name = month_dt.strftime("%B")
    month_label = month_dt.strftime("%B %Y")
    start_iso, end_iso = p_start.isoformat(), p_end.isoformat()

    # 1. Existing bill split & student billing context (reuses frozen snapshot if already sent)
    bill_data = get_bill_split(period)
    bill_summary = bill_data.get("summary", {})
    bill_students = bill_data.get("students", [])

    # 2. All expenses strictly within this reporting month
    expenses = list(
        mongo.db.monthly_expenses.find({"billing_period": period}).sort([("expense_date", 1), ("created_at", 1)])
    )
    total_expense_dec = sum((to_decimal(e.get("amount")) for e in expenses), Decimal("0.00"))

    # Uploaded bill register entries (never exposing stored_filename or server UPLOAD_DIR)
    bill_uploads = [e for e in expenses if e.get("attachment")]

    # 3. Student reduction applications belonging to / overlapping this month
    reductions = list(
        mongo.db.reductions.find({
            "$or": [
                {"billing_period": period},
                {"from_date": {"$lte": end_iso}, "to_date": {"$gte": start_iso}},
            ]
        }).sort([("from_date", 1), ("submitted_at", 1)])
    )

    # 4. Mess sessions & rotation/handover history for this period
    sessions = list(
        mongo.db.mess_sessions.find({
            "$or": [
                {"billing_period": period},
                {"started_at": {"$gte": utc_start, "$lte": utc_end}},
            ]
        }).sort("started_at", 1)
    )
    rotations = list(
        mongo.db.mess_rotations.find({
            "$or": [
                {"previous_billing_period": period},
                {"new_billing_period": period},
                {"created_at": {"$gte": utc_start, "$lte": utc_end}},
            ]
        }).sort("created_at", 1)
    )
    handovers = list(
        mongo.db.handover_records.find({
            "$or": [
                {"billing_period": period},
                {"created_at": {"$gte": utc_start, "$lte": utc_end}},
            ]
        }).sort("created_at", 1)
    )

    # 5. Pending & unresolved requests for this period
    pending_reductions = [r for r in reductions if (r.get("status") or "").lower() == "pending"]
    pending_handovers = [h for h in handovers if (h.get("status") or "").lower() in ("submitted", "proposed")]
    period_feedback = list(
        mongo.db.feedback_reports.find({
            "$or": [
                {"created_at": {"$gte": utc_start, "$lte": utc_end}},
                {"billing_period": period},
            ]
        }).sort("created_at", 1)
    )
    unresolved_feedback = [fb for fb in period_feedback if (fb.get("status") or "").lower() not in ("resolved", "closed")]

    # 6. Administrative & system audit activities within the reporting calendar month (IST)
    audit_logs = list(
        mongo.db.audit_logs.find({
            "timestamp": {"$gte": utc_start, "$lte": utc_end}
        }).sort("timestamp", 1)
    )

    # 7. Complete non-secret DB records (system config, users, students roster, rooms, locks, billing periods, submissions, logs)
    system_config = mongo.db.settings.find_one({"key": "system_config"}) or {}
    all_users = list(
        mongo.db.users.find({}, {"password_hash": 0, "reset_token": 0, "activation_token": 0})
        .sort([("role", 1), ("email", 1)])
    )
    all_students = list(
        mongo.db.students.find({}, {"activation_token": 0, "activation_token_expires": 0})
        .sort([("hostel_room_number", 1), ("student_id", 1)])
    )
    all_rooms = list(mongo.db.rooms.find({}).sort("room_number", 1))
    all_billing_periods = list(mongo.db.billing_periods.find({}).sort("period", -1))
    period_snapshot = mongo.db.bill_snapshots.find_one({"period": period})
    rotation_locks = list(mongo.db.monthly_rotation_locks.find({}).sort("period", -1).limit(24))
    expense_submissions = list(
        mongo.db.expense_submissions.find({
            "$or": [
                {"billing_period": period},
                {"submitted_at": {"$gte": utc_start, "$lte": utc_end}},
            ]
        }).sort("submitted_at", 1)
    )
    period_notifications_count = mongo.db.notifications.count_documents({
        "created_at": {"$gte": utc_start, "$lte": utc_end}
    })
    period_email_logs = list(
        mongo.db.email_logs.find(
            {"created_at": {"$gte": utc_start, "$lte": utc_end}},
            {"body": 0, "html": 0},
        ).sort("created_at", -1).limit(50)
    )

    # Hydrate missing phone numbers in bill_students from students collection (for frozen snapshots)
    mobile_map = {
        s.get("student_id"): s.get("mobile", "")
        for s in all_students
        if s.get("student_id")
    }
    hydrated_bill_students = [
        {**s, "mobile": s.get("mobile") or mobile_map.get(s.get("student_id"), "")}
        for s in bill_students
    ]

    return {
        "period": period,
        "year": month_dt.year,
        "month": month_dt.month,
        "month_name": month_name,
        "month_label": month_label,
        "period_start_iso": start_iso,
        "period_end_iso": end_iso,
        "hostel_name": _get_hostel_name(),
        "bill_data": bill_data,
        "bill_summary": bill_summary,
        "bill_students": hydrated_bill_students,
        "expenses": expenses,
        "total_expense_dec": total_expense_dec,
        "bill_uploads": bill_uploads,
        "reductions": reductions,
        "sessions": sessions,
        "rotations": rotations,
        "handovers": handovers,
        "pending_reductions": pending_reductions,
        "pending_handovers": pending_handovers,
        "period_feedback": period_feedback,
        "unresolved_feedback": unresolved_feedback,
        "audit_logs": audit_logs,
        "system_config": system_config,
        "all_users": all_users,
        "all_students": all_students,
        "all_rooms": all_rooms,
        "all_billing_periods": all_billing_periods,
        "period_snapshot": period_snapshot,
        "rotation_locks": rotation_locks,
        "expense_submissions": expense_submissions,
        "period_notifications_count": period_notifications_count,
        "period_email_logs": period_email_logs,
    }


def generate_monthly_expenses_archive_pdf(period: str) -> bytes:
    """
    Build PDF #1: Dedicated Monthly Expenses & Procurement Report PDF for `period` ('YYYY-MM').
    """
    expenses = list(
        mongo.db.monthly_expenses.find({"billing_period": period}).sort([("expense_date", 1), ("created_at", 1)])
    )
    total_dec = sum((to_decimal(e.get("amount")) for e in expenses), Decimal("0.00"))
    cat_totals = {}
    rooms_seen = set()
    uploaded_cnt = 0
    for e in expenses:
        cat = e.get("category") or "Other"
        cat_totals[cat] = cat_totals.get(cat, Decimal("0.00")) + to_decimal(e.get("amount"))
        if e.get("room_number") is not None:
            rooms_seen.add(str(e["room_number"]))
        if e.get("attachment"):
            uploaded_cnt += 1

    if len(rooms_seen) == 1:
        room_label = next(iter(rooms_seen))
    elif len(rooms_seen) > 1:
        room_label = "Rooms " + ", ".join(sorted(rooms_seen))
    else:
        room_label = "All Rooms"

    summary = {
        "total_entries": len(expenses),
        "uploaded_bills_count": uploaded_cnt,
        "total_amount": float(total_dec),
        "formatted_total_amount": format_inr(total_dec),
        "category_totals": {k: float(v) for k, v in cat_totals.items()},
    }
    buf = generate_expenses_pdf(
        expenses=expenses,
        summary=summary,
        room_number=room_label,
        billing_period=period,
        hostel_name=_get_hostel_name(),
    )
    return buf.getvalue()


def _draw_page_footer(canvas_obj, doc):
    canvas_obj.saveState()
    canvas_obj.setFont("Helvetica", 7.5)
    canvas_obj.setFillColor(colors.HexColor("#64748b"))
    canvas_obj.drawString(
        36,
        20,
        f"GBH Institutional Monthly Archive Report • Confidential Internal Record • IST Generated: {get_now_local().strftime('%d/%m/%Y %I:%M %p')}",
    )
    canvas_obj.drawRightString(A4[0] - 36, 20, f"Page {doc.page}")
    canvas_obj.restoreState()


def generate_monthly_archive_pdf(period: str) -> tuple[bytes, dict]:
    """
    Build the complete 9-section Monthly Institutional PDF report for `period` ('YYYY-MM').
    Returns `(pdf_bytes, non_sensitive_summary)`.
    """
    data = collect_monthly_report_data(period)
    styles = get_base_styles()
    story = []

    hostel_name = data["hostel_name"]
    month_label = data["month_label"]
    bill_summary = data["bill_summary"]
    bill_students = data["bill_students"]
    expenses = data["expenses"]
    bill_uploads = data["bill_uploads"]
    reductions = data["reductions"]
    sessions = data["sessions"]
    rotations = data["rotations"]
    handovers = data["handovers"]
    pending_reductions = data["pending_reductions"]
    pending_handovers = data["pending_handovers"]
    unresolved_feedback = data["unresolved_feedback"]
    audit_logs = data["audit_logs"]
    total_exp_dec = data["total_expense_dec"]

    # Banner
    story.append(
        create_top_banner(
            _t(hostel_name.upper()),
            f"MONTHLY INSTITUTIONAL ARCHIVE REPORT &bull; {_t(month_label.upper())} ({_t(period)})",
            styles,
        )
    )
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 1: Monthly Overview and Summary
    # =========================================================================
    story.append(Paragraph("<b>1. MONTHLY OVERVIEW &amp; INSTITUTIONAL SUMMARY</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    active_room_list = sorted({str(s.get("room_number")) for s in sessions if s.get("room_number")})
    rooms_str = ", ".join(f"Room {r}" for r in active_room_list) if active_room_list else "None recorded"
    overview_rows = [
        [
            Paragraph("<b>Reporting Month:</b>", styles["CardLabel"]),
            Paragraph(f"{_t(month_label)} ({_t(period)})", styles["CardValueBold"]),
            Paragraph("<b>IST Calendar Window:</b>", styles["CardLabel"]),
            Paragraph(f"{_fmt_date_in(data['period_start_iso'])} to {_fmt_date_in(data['period_end_iso'])}", styles["CardValue"]),
        ],
        [
            Paragraph("<b>Billable Students:</b>", styles["CardLabel"]),
            Paragraph(str(len(bill_students)), styles["CardValueBold"]),
            Paragraph("<b>Mess Rooms Operated:</b>", styles["CardLabel"]),
            Paragraph(_t(rooms_str), styles["CardValue"]),
        ],
        [
            Paragraph("<b>Total Mess Expenses:</b>", styles["CardLabel"]),
            Paragraph(f"<b>Rs. {format_inr(total_exp_dec)}</b> ({len(expenses)} entries)", styles["CardValueBold"]),
            Paragraph("<b>Uploaded Bill Invoices:</b>", styles["CardLabel"]),
            Paragraph(f"{len(bill_uploads)} verified attachments", styles["CardValue"]),
        ],
        [
            Paragraph("<b>Meal Per Day (M.P.D.):</b>", styles["CardLabel"]),
            Paragraph(f"Rs. {bill_summary.get('mpd', 0):,.2f} / day", styles["CardValueBold"]),
            Paragraph("<b>Common Charge / Student:</b>", styles["CardLabel"]),
            Paragraph(f"Rs. {bill_summary.get('common_charge', 0):,.2f}", styles["CardValueBold"]),
        ],
        [
            Paragraph("<b>Reductions (Period):</b>", styles["CardLabel"]),
            Paragraph(f"{len(reductions)} total ({len(pending_reductions)} pending)", styles["CardValue"]),
            Paragraph("<b>Pending / Unresolved Items:</b>", styles["CardLabel"]),
            Paragraph(str(len(pending_reductions) + len(pending_handovers) + len(unresolved_feedback)), styles["CardValue"]),
        ],
    ]
    t_over = Table(overview_rows, colWidths=[110, 152, 115, 146])
    t_over.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_over)
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 2: Student Details and Room Assignments
    # =========================================================================
    story.append(Paragraph("<b>2. STUDENT DETAILS, ROOM ASSIGNMENTS &amp; MONTHLY DUES</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    if bill_students:
        st_rows = [[
            Paragraph("SN", styles["TableHeaderCenter"]),
            Paragraph("Student ID", styles["TableHeader"]),
            Paragraph("Name", styles["TableHeader"]),
            Paragraph("Ph No", styles["TableHeaderCenter"]),
            Paragraph("Room", styles["TableHeaderCenter"]),
            Paragraph("Pres", styles["TableHeaderCenter"]),
            Paragraph("Mess Bill", styles["TableHeaderCenter"]),
            Paragraph("Rent", styles["TableHeaderCenter"]),
            Paragraph("Total Payable", styles["TableHeaderCenter"]),
        ]]
        for idx, s in enumerate(bill_students, 1):
            st_rows.append([
                Paragraph(str(idx), styles["TableCellCenter"]),
                Paragraph(_t(s.get("student_id", "")), styles["TableCell"]),
                Paragraph(_t(s.get("name", ""), 22), styles["TableCellBold"]),
                Paragraph(_t(s.get("mobile") or "—", 15), styles["TableCellCenter"]),
                Paragraph(str(s.get("hostel_room_number", "")), styles["TableCellCenter"]),
                Paragraph(f"{s.get('days_present', 0)}d", styles["TableCellCenter"]),
                Paragraph(f"Rs. {s.get('mess_bill', 0):,.0f}", styles["TableCellCenter"]),
                Paragraph(f"Rs. {s.get('room_rent', 0):,.0f}", styles["TableCellCenter"]),
                Paragraph(f"<b>Rs. {s.get('total_payable', 0):,.0f}</b>", styles["TableCellCenter"]),
            ])
        total_txt_style = ParagraphStyle(name="TotalDark", parent=styles["TableCellBold"], textColor=DARK_SLATE, alignment=1)
        st_rows.append([
            Paragraph("", total_txt_style),
            Paragraph("", total_txt_style),
            Paragraph(f"<b>TOTAL ({len(bill_students)} Students)</b>", ParagraphStyle(name="TDLeft", parent=styles["TableCellBold"], textColor=DARK_SLATE)),
            Paragraph("", total_txt_style),
            Paragraph("", total_txt_style),
            Paragraph(f"{data['bill_data'].get('total_student_days', 0)}d", total_txt_style),
            # Same totals as the official sheet and the bill pages: unrounded bills (= expenses) + rent
            Paragraph(f"Rs. {bill_summary.get('sheet_mess_total', bill_summary.get('sum_mess_bills', 0)):,.0f}", total_txt_style),
            Paragraph(f"Rs. {bill_summary.get('sum_rent_bills', 0):,.0f}", total_txt_style),
            Paragraph(f"Rs. {bill_summary.get('sheet_grand_total', bill_summary.get('grand_total_payable', 0)):,.0f}", total_txt_style),
        ])
        t_st = Table(st_rows, colWidths=[22, 68, 96, 62, 34, 34, 62, 54, 91], repeatRows=1)
        t_st.setStyle(_standard_table_style(has_total_row=True))
        story.append(t_st)
        story.append(Spacer(1, 4))
        rules = data["bill_data"].get("payment_rules", {})
        story.append(Paragraph(
            f"<b>Bill Split Summary:</b> Food Cost Rs. {bill_summary.get('total_food_cost', 0):,.2f} + "
            f"Common Cost Rs. {bill_summary.get('total_common_cost', 0):,.2f} = "
            f"Rs. {bill_summary.get('grand_total_expenses', 0):,.2f} | "
            f"Collected Mess Rs. {bill_summary.get('sum_mess_bills', 0):,.0f} + "
            f"Advance Rent Rs. {bill_summary.get('sum_rent_bills', 0):,.0f} = "
            f"Rs. {bill_summary.get('grand_total_payable', 0):,.0f} | "
            f"Due: {_t(rules.get('due_date_formatted', '10th of next month'))} ({_t(rules.get('payable_to', 'Hostel Office'))}) | "
            f"Frozen: {'Yes' if data['bill_data'].get('frozen') else 'Live'}",
            styles["TableCell"],
        ))
    else:
        story.append(Paragraph("No billable students recorded for this reporting month.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 3: Student Reduction Applications, Dates & Approval Statuses
    # =========================================================================
    story.append(Paragraph("<b>3. STUDENT REDUCTION APPLICATIONS &amp; APPROVAL STATUSES</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    if reductions:
        red_rows = [[
            Paragraph("Student ID", styles["TableHeader"]),
            Paragraph("Student Name", styles["TableHeader"]),
            Paragraph("From Date", styles["TableHeaderCenter"]),
            Paragraph("To Date", styles["TableHeaderCenter"]),
            Paragraph("Days", styles["TableHeaderCenter"]),
            Paragraph("Status", styles["TableHeaderCenter"]),
            Paragraph("Reason / Remarks", styles["TableHeader"]),
        ]]
        for r in reductions:
            st = (r.get("status") or "").lower()
            clr = "#15803d" if st == "approved" else ("#b91c1c" if st == "rejected" else "#b45309")
            st_style = ParagraphStyle(name=f"RSt_{st}", parent=styles["TableCellBold"], textColor=colors.HexColor(clr), alignment=1)
            note = " | ".join(p for p in [r.get("reason"), r.get("remarks")] if p)
            red_rows.append([
                Paragraph(_t(r.get("student_id", "")), styles["TableCell"]),
                Paragraph(_t(r.get("student_name", ""), 22), styles["TableCellBold"]),
                Paragraph(_fmt_date_in(r.get("from_date")), styles["TableCellCenter"]),
                Paragraph(_fmt_date_in(r.get("to_date")), styles["TableCellCenter"]),
                Paragraph(str(r.get("total_days", 0)), styles["TableCellCenter"]),
                Paragraph(_t(st.upper()), st_style),
                Paragraph(_t(note or "—", 42), styles["TableCell"]),
            ])
        t_red = Table(red_rows, colWidths=[68, 92, 62, 62, 34, 62, 143], repeatRows=1)
        t_red.setStyle(_standard_table_style())
        story.append(t_red)
    else:
        story.append(Paragraph("No student reduction applications recorded for this reporting month.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 4: Complete Expense Records
    # =========================================================================
    story.append(Paragraph("<b>4. COMPLETE EXPENSE RECORDS (REPORTING MONTH)</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    if expenses:
        exp_rows = [[
            Paragraph("Date", styles["TableHeaderCenter"]),
            Paragraph("Room", styles["TableHeaderCenter"]),
            Paragraph("Category", styles["TableHeader"]),
            Paragraph("Description", styles["TableHeader"]),
            Paragraph("Session ID", styles["TableHeader"]),
            Paragraph("Amount (INR)", styles["TableHeaderCenter"]),
        ]]
        for e in expenses:
            exp_rows.append([
                Paragraph(_fmt_date_in(e.get("expense_date")), styles["TableCellCenter"]),
                Paragraph(str(e.get("room_number", "")), styles["TableCellCenter"]),
                Paragraph(_t(e.get("category", ""), 22), styles["TableCellBold"]),
                Paragraph(_t(e.get("description") or "—", 36), styles["TableCell"]),
                Paragraph(_t(e.get("session_id") or "Legacy", 20), styles["TableCell"]),
                Paragraph(f"Rs. {format_inr(e.get('amount'))}", styles["TableCellCenter"]),
            ])
        total_w = ParagraphStyle(name="ExpTot", parent=styles["TableCellBold"], textColor=DARK_SLATE, alignment=1)
        exp_rows.append([
            Paragraph("TOTAL", total_w),
            Paragraph("", total_w),
            Paragraph("", total_w),
            Paragraph(f"{len(expenses)} recorded expenses", ParagraphStyle(name="ExpTotL", parent=styles["TableCellBold"], textColor=DARK_SLATE)),
            Paragraph("", total_w),
            Paragraph(f"Rs. {format_inr(total_exp_dec)}", total_w),
        ])
        t_exp = Table(exp_rows, colWidths=[60, 38, 96, 152, 95, 82], repeatRows=1)
        t_exp.setStyle(_standard_table_style(has_total_row=True))
        story.append(t_exp)
    else:
        story.append(Paragraph("No mess expenses recorded for this reporting month.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 5: Uploaded Bill Register (Secure References Only)
    # =========================================================================
    story.append(Paragraph("<b>5. UPLOADED BILL REGISTER (SECURE REFERENCES)</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    if bill_uploads:
        bill_rows = [[
            Paragraph("Bill Date", styles["TableHeaderCenter"]),
            Paragraph("Reference ID", styles["TableHeader"]),
            Paragraph("Vendor / Recorded By", styles["TableHeader"]),
            Paragraph("Description", styles["TableHeader"]),
            Paragraph("Document Label", styles["TableHeader"]),
            Paragraph("Amount (INR)", styles["TableHeaderCenter"]),
        ]]
        for e in bill_uploads:
            att = e.get("attachment") or {}
            ref_id = f"REF-{str(e.get('_id', ''))[:8].upper()}"
            vendor_or_actor = e.get("vendor") or e.get("created_by") or "Not specified"
            # Never expose stored_filename or local storage paths; only original filename & extension
            doc_label = att.get("original_filename") or f"Voucher.{att.get('ext', 'pdf')}"
            bill_rows.append([
                Paragraph(_fmt_date_in(e.get("expense_date")), styles["TableCellCenter"]),
                Paragraph(_t(ref_id), styles["TableCellBold"]),
                Paragraph(_t(vendor_or_actor, 24), styles["TableCell"]),
                Paragraph(_t(e.get("description") or e.get("category", "—"), 28), styles["TableCell"]),
                Paragraph(_t(doc_label, 26), styles["TableCell"]),
                Paragraph(f"Rs. {format_inr(e.get('amount'))}", styles["TableCellCenter"]),
            ])
        t_bills = Table(bill_rows, colWidths=[60, 74, 100, 120, 99, 70], repeatRows=1)
        t_bills.setStyle(_standard_table_style())
        story.append(t_bills)
    else:
        story.append(Paragraph("No bill documents uploaded for this reporting month.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 6: Monthly Financial Summary and Category Totals
    # =========================================================================
    story.append(Paragraph("<b>6. MONTHLY FINANCIAL SUMMARY &amp; EXPENSE TOTALS</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    cat_totals = {}
    for e in expenses:
        c_name = e.get("category", "Other")
        cat_totals[c_name] = cat_totals.get(c_name, Decimal("0.00")) + to_decimal(e.get("amount"))

    fin_rows = [[
        Paragraph("Financial Head / Expense Category", styles["TableHeader"]),
        Paragraph("Group / Basis", styles["TableHeaderCenter"]),
        Paragraph("Amount (INR)", styles["TableHeaderCenter"]),
    ]]
    for c_name, c_amt in sorted(cat_totals.items()):
        grp = "Food Cost (Group A)" if any(k in c_name.lower() for k in ("vegetable", "coconut", "provision", "milk")) else "Common Cost (Group B)"
        fin_rows.append([
            Paragraph(_t(c_name), styles["TableCellBold"]),
            Paragraph(grp, styles["TableCellCenter"]),
            Paragraph(f"Rs. {format_inr(c_amt)}", styles["TableCellCenter"]),
        ])
    fin_rows.extend([
        [
            Paragraph("<b>Total Food Cost (Group A)</b>", styles["TableCellBold"]),
            Paragraph("Divided by Student-Days", styles["TableCellCenter"]),
            Paragraph(f"<b>Rs. {bill_summary.get('total_food_cost', 0):,.2f}</b>", styles["TableCellCenter"]),
        ],
        [
            Paragraph("<b>Total Common Cost (Group B)</b>", styles["TableCellBold"]),
            Paragraph("Divided Equally Among Students", styles["TableCellCenter"]),
            Paragraph(f"<b>Rs. {bill_summary.get('total_common_cost', 0):,.2f}</b>", styles["TableCellCenter"]),
        ],
        [
            Paragraph("<b>Grand Total Expenses</b>", ParagraphStyle(name="FTW", parent=styles["TableCellBold"], textColor=DARK_SLATE)),
            Paragraph("Authoritative Period Total", ParagraphStyle(name="FTWC", parent=styles["TableCellBold"], textColor=DARK_SLATE, alignment=1)),
            Paragraph(f"<b>Rs. {format_inr(total_exp_dec)}</b>", ParagraphStyle(name="FTWR", parent=styles["TableCellBold"], textColor=DARK_SLATE, alignment=1)),
        ],
    ])
    t_fin = Table(fin_rows, colWidths=[230, 173, 120], repeatRows=1)
    t_fin.setStyle(_standard_table_style(has_total_row=True))
    story.append(t_fin)
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 7: Room Rotation and Representative Handover Details
    # =========================================================================
    story.append(Paragraph("<b>7. MESS ROOM ROTATION, SESSIONS &amp; HANDOVER DETAILS</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    if sessions or handovers or rotations:
        rot_rows = [[
            Paragraph("Session / Record", styles["TableHeader"]),
            Paragraph("Mess Room", styles["TableHeaderCenter"]),
            Paragraph("Type / Workflow", styles["TableHeaderCenter"]),
            Paragraph("Actor / Reviewer", styles["TableHeader"]),
            Paragraph("Period / Window (IST)", styles["TableHeader"]),
            Paragraph("Status", styles["TableHeaderCenter"]),
        ]]
        for s in sessions:
            s_total = sum((to_decimal(e.get("amount")) for e in expenses if e.get("session_id") == s.get("session_id")), Decimal("0.00"))
            rot_rows.append([
                Paragraph(_t(s.get("session_id", "")), styles["TableCellBold"]),
                Paragraph(f"Room {s.get('room_number', '')}", styles["TableCellCenter"]),
                Paragraph(_t((s.get("assignment_type") or "automatic").title()), styles["TableCellCenter"]),
                Paragraph(_t(s.get("assigned_by") or "SYSTEM", 22), styles["TableCell"]),
                Paragraph(f"{_fmt_date_in(s.get('started_at'))} | Rs. {format_inr(s_total)}", styles["TableCell"]),
                Paragraph(_t((s.get("status") or "").upper()), styles["TableCellCenter"]),
            ])
        for h in handovers:
            rot_rows.append([
                Paragraph(f"Handover #{str(h.get('_id', ''))[:8]}", styles["TableCell"]),
                Paragraph(f"{h.get('previous_active_room', '?')} -> {h.get('upcoming_room', '?')}", styles["TableCellCenter"]),
                Paragraph("Handover", styles["TableCellCenter"]),
                Paragraph(_t(h.get("reviewed_by") or h.get("submitted_by") or "—", 22), styles["TableCell"]),
                Paragraph(_fmt_date_in(h.get("created_at")), styles["TableCell"]),
                Paragraph(_t((h.get("status") or "").upper()), styles["TableCellCenter"]),
            ])
        t_rot = Table(rot_rows, colWidths=[108, 62, 68, 95, 130, 60], repeatRows=1)
        t_rot.setStyle(_standard_table_style())
        story.append(t_rot)
    else:
        story.append(Paragraph("No mess room sessions or handover records logged for this reporting month.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 8: Pending Requests and Unresolved Records
    # =========================================================================
    story.append(Paragraph("<b>8. PENDING REQUESTS &amp; UNRESOLVED RECORDS</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    unresolved_rows = [[
        Paragraph("Record Type", styles["TableHeader"]),
        Paragraph("Reference / Identifier", styles["TableHeader"]),
        Paragraph("Details", styles["TableHeader"]),
        Paragraph("Date (IST)", styles["TableHeaderCenter"]),
        Paragraph("State", styles["TableHeaderCenter"]),
    ]]
    for r in pending_reductions:
        unresolved_rows.append([
            Paragraph("Reduction Request", styles["TableCellBold"]),
            Paragraph(_t(r.get("student_id", "")), styles["TableCell"]),
            Paragraph(_t(f"{r.get('student_name', '')} ({r.get('total_days', 0)}d): {r.get('reason', '')}", 42), styles["TableCell"]),
            Paragraph(_fmt_date_in(r.get("submitted_at") or r.get("from_date")), styles["TableCellCenter"]),
            Paragraph("PENDING", styles["TableCellCenter"]),
        ])
    for h in pending_handovers:
        unresolved_rows.append([
            Paragraph("Handover Review", styles["TableCellBold"]),
            Paragraph(f"Room {h.get('previous_active_room')} -> {h.get('upcoming_room')}", styles["TableCell"]),
            Paragraph(_t(h.get("handover_remarks") or "Awaiting Admin decision", 42), styles["TableCell"]),
            Paragraph(_fmt_date_in(h.get("created_at")), styles["TableCellCenter"]),
            Paragraph(_t((h.get("status") or "PENDING").upper()), styles["TableCellCenter"]),
        ])
    for fb in unresolved_feedback:
        unresolved_rows.append([
            Paragraph("Student Feedback", styles["TableCellBold"]),
            Paragraph(_t(fb.get("student_id") or fb.get("category") or "Feedback"), styles["TableCell"]),
            Paragraph(_t(fb.get("subject") or fb.get("message") or "Unresolved feedback", 42), styles["TableCell"]),
            Paragraph(_fmt_date_in(fb.get("created_at")), styles["TableCellCenter"]),
            Paragraph(_t((fb.get("status") or "OPEN").upper()), styles["TableCellCenter"]),
        ])

    if len(unresolved_rows) > 1:
        t_unres = Table(unresolved_rows, colWidths=[92, 92, 189, 86, 64], repeatRows=1)
        t_unres.setStyle(_standard_table_style())
        story.append(t_unres)
    else:
        story.append(Paragraph("No pending requests or unresolved records for this reporting month.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 9: Administrative Activities & Audit History
    # =========================================================================
    story.append(Paragraph("<b>9. ADMINISTRATIVE ACTIVITIES &amp; AUDIT HISTORY</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))

    if audit_logs:
        audit_rows = [[
            Paragraph("Timestamp (IST)", styles["TableHeader"]),
            Paragraph("Actor (Role)", styles["TableHeader"]),
            Paragraph("Action", styles["TableHeader"]),
            Paragraph("Target / Remarks", styles["TableHeader"]),
        ]]
        for a in audit_logs[:80]:
            target_info = f"{a.get('target_type', '')}:{a.get('target_id', '')}"
            if a.get("remarks"):
                target_info = f"{target_info} — {a.get('remarks')}"
            audit_rows.append([
                Paragraph(_fmt_date_in(a.get("timestamp")), styles["TableCell"]),
                Paragraph(_t(f"{a.get('actor', '')} ({a.get('actor_role', '')})", 28), styles["TableCell"]),
                Paragraph(_t(a.get("action", ""), 30), styles["TableCellBold"]),
                Paragraph(_t(target_info, 48), styles["TableCell"]),
            ])
        t_aud = Table(audit_rows, colWidths=[92, 118, 130, 183], repeatRows=1)
        t_aud.setStyle(_standard_table_style())
        story.append(t_aud)
        if len(audit_logs) > 80:
            story.append(Spacer(1, 4))
            story.append(Paragraph(f"Showing first 80 of {len(audit_logs)} audit events recorded during {_t(month_label)}.", styles["CardLabel"]))
    else:
        story.append(Paragraph("No audit trail events recorded during this reporting month.", styles["CardValue"]))

    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 10: Complete User Accounts Directory (Non-Secret)
    # =========================================================================
    all_users = data["all_users"]
    story.append(Paragraph(f"<b>10. COMPLETE USER ACCOUNTS DIRECTORY ({len(all_users)} Accounts)</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))
    if all_users:
        usr_rows = [[
            Paragraph("Name", styles["TableHeader"]),
            Paragraph("Login Email", styles["TableHeader"]),
            Paragraph("Role", styles["TableHeaderCenter"]),
            Paragraph("Room", styles["TableHeaderCenter"]),
            Paragraph("Verified", styles["TableHeaderCenter"]),
            Paragraph("Status", styles["TableHeaderCenter"]),
        ]]
        for u in all_users:
            usr_rows.append([
                Paragraph(_t(u.get("name") or "User", 22), styles["TableCellBold"]),
                Paragraph(_t(u.get("email", ""), 32), styles["TableCell"]),
                Paragraph(_t((u.get("role") or "").upper()), styles["TableCellCenter"]),
                Paragraph(str(u.get("assigned_room") or "—"), styles["TableCellCenter"]),
                Paragraph("YES" if u.get("email_verified") else "NO", styles["TableCellCenter"]),
                Paragraph("ACTIVE" if u.get("is_active", True) else "INACTIVE", styles["TableCellCenter"]),
            ])
        t_usr = Table(usr_rows, colWidths=[105, 165, 88, 45, 58, 62], repeatRows=1)
        t_usr.setStyle(_standard_table_style())
        story.append(t_usr)
    else:
        story.append(Paragraph("No user accounts found in database.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 11: Complete Students Roster & Hostel Rooms Directory
    # =========================================================================
    all_students = data["all_students"]
    story.append(Paragraph(f"<b>11. COMPLETE HOSTEL STUDENT ROSTER ({len(all_students)} Students)</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))
    if all_students:
        roster_rows = [[
            Paragraph("Student ID", styles["TableHeader"]),
            Paragraph("Full Name", styles["TableHeader"]),
            Paragraph("Mobile", styles["TableHeaderCenter"]),
            Paragraph("Email", styles["TableHeader"]),
            Paragraph("Room", styles["TableHeaderCenter"]),
            Paragraph("Rent", styles["TableHeaderCenter"]),
            Paragraph("Status", styles["TableHeaderCenter"]),
        ]]
        for s in all_students:
            rent_val = to_decimal(s.get("monthly_rent") or 0)
            roster_rows.append([
                Paragraph(_t(s.get("student_id", "")), styles["TableCell"]),
                Paragraph(_t(s.get("name", ""), 20), styles["TableCellBold"]),
                Paragraph(_t(s.get("mobile") or "—", 15), styles["TableCellCenter"]),
                Paragraph(_t(s.get("email", ""), 26), styles["TableCell"]),
                Paragraph(str(s.get("hostel_room_number", "")), styles["TableCellCenter"]),
                Paragraph(f"Rs.{rent_val:,.0f}", styles["TableCellCenter"]),
                Paragraph(_t((s.get("account_status") or "").upper(), 16), styles["TableCellCenter"]),
            ])
        t_ros = Table(roster_rows, colWidths=[68, 92, 62, 126, 36, 52, 87], repeatRows=1)
        t_ros.setStyle(_standard_table_style())
        story.append(t_ros)
    else:
        story.append(Paragraph("No students found in database.", styles["CardValue"]))
    story.append(Spacer(1, 10))

    all_rooms = data["all_rooms"]
    story.append(Paragraph(f"<b>12. HOSTEL MESS ROOMS &amp; SYSTEM CONFIGURATION SNAPSHOT ({len(all_rooms)} Rooms)</b>", styles["SectionHeader"]))
    story.append(Spacer(1, 4))
    if all_rooms:
        rm_rows = [[
            Paragraph("Room", styles["TableHeaderCenter"]),
            Paragraph("Floor", styles["TableHeaderCenter"]),
            Paragraph("Monthly Rent", styles["TableHeaderCenter"]),
            Paragraph("Representative Name", styles["TableHeader"]),
            Paragraph("Representative Email", styles["TableHeader"]),
            Paragraph("Status", styles["TableHeaderCenter"]),
        ]]
        for r in all_rooms:
            rep = r.get("representative") or {}
            rm_rows.append([
                Paragraph(str(r.get("room_number", "")), styles["TableCellBold"]),
                Paragraph(str(r.get("floor", "")), styles["TableCellCenter"]),
                Paragraph(f"Rs. {to_decimal(r.get('monthly_rent') or 0):,.0f}", styles["TableCellCenter"]),
                Paragraph(_t(rep.get("name") or "—", 24), styles["TableCell"]),
                Paragraph(_t(rep.get("email") or "—", 28), styles["TableCell"]),
                Paragraph("ACTIVE" if r.get("is_current_active") else "INACTIVE", styles["TableCellCenter"]),
            ])
        t_rm = Table(rm_rows, colWidths=[42, 42, 76, 128, 165, 70], repeatRows=1)
        t_rm.setStyle(_standard_table_style())
        story.append(t_rm)
        story.append(Spacer(1, 6))

    sys_cfg = data["system_config"]
    seq_str = ", ".join(str(x) for x in (sys_cfg.get("rotation_sequence") or [])) or "Default"
    bp_summary = ", ".join(
        f"{bp.get('period')}({bp.get('status')})"
        for bp in data["all_billing_periods"][:12]
    ) or "None"
    lock_summary = ", ".join(
        f"{lk.get('period')}:{lk.get('status')}"
        for lk in data["rotation_locks"][:8]
    ) or "None"
    sys_rows = [
        [Paragraph("<b>Hostel Name:</b>", styles["CardLabel"]), Paragraph(_t(sys_cfg.get("hostel_name") or hostel_name), styles["CardValue"])],
        [Paragraph("<b>Auto Rotation:</b>", styles["CardLabel"]), Paragraph(f"Enabled={bool(sys_cfg.get('auto_rotation_enabled', True))} | Wrap={bool(sys_cfg.get('rotation_wrap_around', True))} | Sequence: {_t(seq_str)}", styles["CardValue"])],
        [Paragraph("<b>Billing Periods:</b>", styles["CardLabel"]), Paragraph(_t(bp_summary), styles["CardValue"])],
        [Paragraph("<b>Rotation Locks:</b>", styles["CardLabel"]), Paragraph(_t(lock_summary), styles["CardValue"])],
        [Paragraph("<b>Period Comms &amp; Logs:</b>", styles["CardLabel"]), Paragraph(f"Notifications: {data['period_notifications_count']} | Emails Logged: {len(data['period_email_logs'])} | Feedback: {len(data['period_feedback'])} | Expense Submissions: {len(data['expense_submissions'])}", styles["CardValue"])],
    ]
    t_sys = Table(sys_rows, colWidths=[125, 398])
    t_sys.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_sys)

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=4))
    story.append(
        Paragraph(
            f"{_t(hostel_name)} &bull; Automated Institutional Monthly Archive &bull; {_t(month_label)}",
            styles["FooterText"],
        )
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
        title=f"GBH Monthly Report - {month_label}",
        author="GBH Institutional Archiver",
    )
    doc.build(story, onFirstPage=_draw_page_footer, onLaterPages=_draw_page_footer)
    pdf_bytes = buf.getvalue()

    summary = {
        "period": period,
        "year": data["year"],
        "month": data["month"],
        "month_name": data["month_name"],
        "month_label": month_label,
        "student_count": len(bill_students),
        "expense_count": len(expenses),
        "total_expenses": float(total_exp_dec),
        "formatted_total_expenses": format_inr(total_exp_dec),
        "uploaded_bills_count": len(bill_uploads),
        "reductions_count": len(reductions),
        "pending_unresolved_count": len(pending_reductions) + len(pending_handovers) + len(unresolved_feedback),
        "rotations_count": len(sessions) + len(handovers),
        "audit_events_count": len(audit_logs),
    }
    return pdf_bytes, summary
