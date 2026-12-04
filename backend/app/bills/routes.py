from flask import Blueprint, request, g, make_response
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required
from app.common.timezone import get_current_billing_period, is_valid_period
from app.extensions import mongo
from app.bills.service import get_bill_split, freeze_bill_split, is_period_frozen
from app.reports.generator import generate_bill_sheet_pdf, generate_student_monthly_bill_pdf
from app.notifications.service import send_email, get_base_email_template, create_in_app_notification, esc
from app.audit.service import log_audit_event

bills_bp = Blueprint("bills", __name__)

def _requested_period(raw):
    """The requested 'YYYY-MM' period (active period by default), or None when malformed."""
    period = (raw or "").strip() or get_current_billing_period()
    return period if is_valid_period(period) else None

def _invalid_period():
    return error_response("Invalid billing period. Expected YYYY-MM.", 400)

@bills_bp.route("/periods", methods=["GET"])
@jwt_required
def get_available_bill_periods():
    """
    Get all distinct billing periods that have recorded expenses in the database,
    along with their total expense amount and expense entry count.
    Only periods from actual recorded expenses in the database are returned.
    """
    from app.common.decimal_util import to_decimal

    db_periods = mongo.db.monthly_expenses.distinct("billing_period")
    periods = [p for p in db_periods if p and isinstance(p, str)]
    active_period = get_current_billing_period()
    if not periods and active_period:
        periods = [active_period]
    periods = sorted(periods, reverse=True)

    # All periods present anywhere in sessions, reductions, billing_periods, or expenses
    # so Bill Split / Reductions / Reports pages can view historical months cleanly.
    all_raw = set(periods)
    for col, field in (
        ("billing_periods", "period"),
        ("mess_sessions", "billing_period"),
        ("reductions", "billing_period"),
    ):
        for val in mongo.db[col].distinct(field):
            if val and isinstance(val, str):
                all_raw.add(val)
    if active_period:
        all_raw.add(active_period)
    all_periods = sorted(all_raw, reverse=True)

    period_totals = {}
    for p in periods:
        exps = list(mongo.db.monthly_expenses.find({"billing_period": p}, {"amount": 1, "room_number": 1}))
        tot = sum(to_decimal(e.get("amount", 0)) for e in exps)
        rooms_in_period = sorted({int(e["room_number"]) for e in exps if e.get("room_number") is not None})
        period_totals[p] = {
            "total_amount": float(tot),
            "formatted_amount": f"₹ {float(tot):,.2f}",
            "expense_count": len(exps),
            "rooms": rooms_in_period,
        }

    return success_response({
        "periods": periods,
        "all_periods": all_periods,
        "active_period": active_period,
        "period_totals": period_totals
    })

@bills_bp.route("/split", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def get_monthly_bill_split():
    """
    Get the complete institutional monthly bill split across all students.
    Only accessible by Admin and the active Mess Representative.
    """
    period = _requested_period(request.args.get("period"))
    if not period:
        return _invalid_period()
    data = get_bill_split(period)
    return success_response(data)

@bills_bp.route("/my-bill", methods=["GET"])
@jwt_required
def get_my_bill():
    """
    Get personal monthly mess and rent bill breakdown for the authenticated student
    (or any student if requested by Admin / Mess Rep).
    """
    user = g.current_user
    period = _requested_period(request.args.get("period"))
    if not period:
        return _invalid_period()
    requested_student_id = request.args.get("student_id", "").strip()

    data = get_bill_split(period)

    target_email = user["email"]
    target_student_id = user.get("student_id")

    # If Admin or Mess Rep asks for a specific student
    if user["role"] in ["admin", "mess_representative"] and requested_student_id:
        target_student_id = requested_student_id

    # Find the student's bill in the split list
    student_bill = None
    for s in data["students"]:
        if target_student_id and s["student_id"] == target_student_id:
            student_bill = s
            break
        elif not target_student_id and s["email"].lower() == target_email.lower():
            student_bill = s
            break

    if not student_bill:
        # Fallback if student is not found or mock period has no matching student
        return error_response(
            f"No bill record found for the requested student for period {period}.",
            404
        )

    return success_response({
        "period": period,
        "days_in_month": data["days_in_month"],
        "summary": {
            "mpd": data["summary"]["mpd"],
            "common_charge": data["summary"]["common_charge"],
            "total_student_days": data["total_student_days"],
            "student_count": data["student_count"],
            "grand_total_expenses": data["summary"]["grand_total_expenses"],
        },
        "student": student_bill,
        "payment_rules": data["payment_rules"]
    })

@bills_bp.route("/export.pdf", methods=["GET"])
@jwt_required
@roles_required("admin", "mess_representative")
def export_bill_sheet_pdf():
    """
    Generate and download official PDF bill sheet. It lists every resident's dues, so like
    /bills/split it is limited to Admin and the active Mess Representative (any logged-in
    student could previously download it).
    """
    period = _requested_period(request.args.get("period"))
    if not period:
        return _invalid_period()
    data = get_bill_split(period)
    students = data.get("students") or []
    missing_ids = [s.get("student_id") for s in students if s.get("student_id") and not s.get("mobile")]
    if missing_ids:
        mobile_map = {
            doc["student_id"]: doc.get("mobile", "")
            for doc in mongo.db.students.find(
                {"student_id": {"$in": missing_ids}},
                {"student_id": 1, "mobile": 1},
            )
            if doc.get("student_id")
        }
        if mobile_map:
            data = {
                **data,
                "students": [
                    {**s, "mobile": s.get("mobile") or mobile_map.get(s.get("student_id"), "")}
                    for s in students
                ],
            }

    pdf_res = generate_bill_sheet_pdf(data)
    pdf_bytes = pdf_res.getvalue() if hasattr(pdf_res, 'getvalue') else pdf_res
    
    response = make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename=GBH_Bill_Sheet_{period}.pdf"
    return response

@bills_bp.route("/send-expenses", methods=["POST"])
@jwt_required
@roles_required("admin")
def send_monthly_expenses_bills():
    """
    Dispatch itemized monthly expenses and personalized PDF bills to all students.
    Only available when the billing portal is locked by administration.
    """
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if not cfg or not cfg.get("reductions_locked", False):
        return error_response(
            "Cannot send expenses while billing portal is unlocked. Please lock the portal before dispatching monthly bills.",
            400
        )

    data = request.get_json(silent=True) or {}
    period = _requested_period(str(data.get("period") or ""))
    if not period:
        return _invalid_period()

    # Freeze the month first: every student receives, and will later see, exactly these numbers
    bill_split = freeze_bill_split(period, g.current_user["email"])
    students = bill_split.get("students", [])
    summary = bill_split.get("summary", {})
    payment_rules = bill_split.get("payment_rules", {})

    sent_count = 0
    failed_count = 0

    for s in students:
        email = (s.get("email") or "").strip()
        if not email:
            continue

        try:
            pdf_buf = generate_student_monthly_bill_pdf(s, period, summary, payment_rules)
            pdf_bytes = pdf_buf.getvalue()
            pdf_name = f"GBH_Bill_{period}_{s.get('student_id', 'resident')}.pdf"

            student_name = s.get("name", "Student")
            total_payable = s.get("total_payable", 0.0)
            food_cost = s.get("food_cost", 0.0)
            common_cost = s.get("common_cost", 0.0)
            mess_bill = s.get("mess_bill", 0.0)
            room_rent = s.get("room_rent", 0.0)
            days_present = s.get("days_present", 30)
            reduction_days = s.get("reduction_days", 0)
            mpd = summary.get("mpd", 0.0)
            grand_expenses = summary.get("grand_total_expenses", 0.0)
            due_date = payment_rules.get("due_date_formatted", "10th of next month")

            html_content = f"""
            <p>Dear <strong>{esc(student_name)}</strong> (ID: {esc(s.get('student_id'))}, Room: {esc(s.get('hostel_room_number'))}),</p>
            <p>The monthly hostel mess and room rent bill for <strong>{period}</strong> has been finalized by administration.</p>
            
            <div style="background-color: #f1f5f9; border-left: 4px solid #2563eb; padding: 16px; margin: 20px 0; border-radius: 4px;">
              <p style="margin: 0; font-size: 13px; color: #475569;">Total Amount Payable</p>
              <h2 style="margin: 4px 0 0 0; font-size: 28px; color: #0f172a;">₹ {total_payable:,.2f}</h2>
              <p style="margin: 4px 0 0 0; font-size: 12px; color: #64748b;">Due Date: <strong>{due_date}</strong></p>
            </div>

            <h3 style="color: #1e293b; font-size: 14px; margin-top: 18px;">Your Monthly Bill Breakdown:</h3>
            <table style="width: 100%; border-collapse: collapse; font-size: 13px; margin-bottom: 20px;">
              <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 8px 0; color: #64748b;">Attendance / Present Days:</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold; color: #0f172a;">{days_present} days ({reduction_days} days reduction)</td>
              </tr>
              <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 8px 0; color: #64748b;">Daily Food Cost (M.P.D):</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold; color: #0f172a;">₹ {mpd:,.2f} / day</td>
              </tr>
              <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 8px 0; color: #64748b;">Food Cost Share:</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold; color: #0f172a;">₹ {food_cost:,.2f}</td>
              </tr>
              <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 8px 0; color: #64748b;">Common Charges Share:</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold; color: #0f172a;">₹ {common_cost:,.2f}</td>
              </tr>
              <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 8px 0; color: #64748b;">Mess Bill Subtotal:</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold; color: #0f172a;">₹ {mess_bill:,.2f}</td>
              </tr>
              <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 8px 0; color: #64748b;">Fixed Room Rent:</td>
                <td style="padding: 8px 0; text-align: right; font-weight: bold; color: #0f172a;">₹ {room_rent:,.2f}</td>
              </tr>
              <tr style="border-top: 2px solid #0f172a; font-weight: bold;">
                <td style="padding: 10px 0; color: #0f172a;">Grand Total Payable:</td>
                <td style="padding: 10px 0; text-align: right; color: #16a34a; font-size: 16px;">₹ {total_payable:,.2f}</td>
              </tr>
            </table>

            <div style="background-color: #eff6ff; border: 1px solid #bfdbfe; border-radius: 6px; padding: 12px; font-size: 12px; color: #1e40af; margin-bottom: 20px;">
              <strong>Hostel Overall Expenses:</strong> Grand total recorded expenses for {period}: <strong>₹ {grand_expenses:,.2f}</strong>.
              Your official itemized statement PDF is attached to this email.
            </div>

            <p style="font-size: 12px; color: #64748b;">Please verify your details and pay before the due date to avoid late fines.</p>
            """

            subject = f"Monthly Mess & Room Rent Bill - {period} - ₹{total_payable:,.2f}"
            template = get_base_email_template("Monthly Hostel Bill Statement", html_content)

            ok = send_email(
                to_email=email,
                subject=subject,
                html_body=template,
                attachment_data=pdf_bytes,
                attachment_name=pdf_name
            )
            if ok:
                sent_count += 1
            else:
                failed_count += 1

            # In-app notification
            create_in_app_notification(
                recipient_email=email,
                recipient_role="student",
                title=f"Monthly Bill for {period}: ₹{total_payable:,.2f}",
                message=f"Your monthly mess and room bill for {period} is ₹{total_payable:,.2f}. Due date: {due_date}. An itemized copy has been sent to your email.",
                category="billing"
            )
        except Exception as e:
            failed_count += 1
            print(f"[SEND BILLS ERROR for {email}]: {e}")

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="MONTHLY_EXPENSES_MAILS_DISPATCHED",
        target_type="bills",
        target_id=period,
        new_values={"sent_count": sent_count, "failed_count": failed_count, "period": period},
        ip_address=request.remote_addr or ""
    )

    return success_response({
        "period": period,
        "frozen": True,
        "sent_count": sent_count,
        "failed_count": failed_count,
        "total_students": len(students)
    }, f"Monthly expenses statements successfully dispatched to {sent_count} students with attached PDF bills.")


@bills_bp.route("/<period>/reopen", methods=["POST"])
@jwt_required
@roles_required("admin")
def reopen_bill_period(period):
    """
    Unfreeze a month whose bills were already sent, so corrections (expenses, absences,
    residents) are reflected again. The next dispatch freezes the corrected bills.
    """
    if not is_valid_period(period):
        return _invalid_period()
    if not is_period_frozen(period):
        return error_response(f"Bills for {period} have not been sent, so there is nothing to reopen.", 400)
    data = request.get_json(silent=True) or {}
    reason = str(data.get("reason") or "").strip()
    if not reason:
        return error_response("A reason is required to reopen a month whose bills were already sent.", 400)

    snapshot = mongo.db.bill_snapshots.find_one({"period": period})
    mongo.db.bill_snapshots.delete_one({"period": period})
    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="BILL_PERIOD_REOPENED",
        target_type="bills",
        target_id=period,
        previous_values={"frozen_at": snapshot.get("frozen_at"), "frozen_by": snapshot.get("frozen_by"),
                         "sum_mess_bills": snapshot.get("data", {}).get("summary", {}).get("sum_mess_bills")},
        remarks=reason,
        ip_address=request.remote_addr or ""
    )
    return success_response({"period": period, "frozen": False},
                            f"Bills for {period} reopened. Re-send them to students after making corrections.")
