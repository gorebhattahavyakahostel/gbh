import io
import uuid
from datetime import datetime, timezone, timedelta
from flask import Blueprint, request, g, send_file, make_response
from bson import ObjectId
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, PageBreak

from app.extensions import mongo
from app.config import Config
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, roles_required
from app.common.security import generate_otp, hash_otp, verify_otp_hash, verify_password
from app.audit.service import log_audit_event
from app.reports.generator import _t
from app.notifications.service import send_email, get_base_email_template, esc

storage_bp = Blueprint("storage", __name__)

def clean_num(val, default=0.0):
    if val is None:
        return default
    try:
        return float(str(val))
    except Exception:
        return default

def check_and_execute_expired_purge():
    """Check if a scheduled 3-day purge has reached its execution time and execute it."""
    purge_rec = mongo.db.system_purge.find_one({"status": "scheduled"})
    if not purge_rec:
        return None
    now_utc = datetime.now(timezone.utc)
    purge_at = purge_rec.get("purge_at")
    if purge_at and purge_at.tzinfo is None:
        purge_at = purge_at.replace(tzinfo=timezone.utc)
    
    if purge_at and now_utc >= purge_at:
        # Execute permanent wipe
        # Keep only master admin
        mongo.db.users.delete_many({"email": {"$ne": "admin@gbh.local"}})
        mongo.db.students.delete_many({})
        mongo.db.reductions.delete_many({})
        mongo.db.monthly_expenses.delete_many({})
        mongo.db.bill_snapshots.delete_many({})  # frozen bills hold students' names and amounts
        mongo.db.notifications.delete_many({})
        mongo.db.email_logs.delete_many({})
        mongo.db.otp_verifications.delete_many({})
        mongo.db.handover_records.delete_many({})
        mongo.db.mess_rotations.delete_many({})
        mongo.db.mess_sessions.delete_many({})
        mongo.db.expense_submissions.delete_many({})
        mongo.db.monthly_rotation_locks.delete_many({})
        
        mongo.db.system_purge.update_one(
            {"_id": purge_rec["_id"]},
            {"$set": {"status": "executed", "executed_at": now_utc}}
        )
        log_audit_event(
            actor="SYSTEM_AUTO_PURGE",
            actor_role="system",
            action="SYSTEM_DATA_PERMANENTLY_PURGED",
            target_type="database",
            target_id="all",
            remarks="Permanent system wipe completed after 3-day scheduled period.",
            ip_address="127.0.0.1"
        )
        return {"status": "executed", "executed_at": now_utc.isoformat()}
    return purge_rec

@storage_bp.route("/stats", methods=["GET"])
@jwt_required
@roles_required("admin")
def get_storage_stats():
    """Get database record counts and storage breakdown."""
    check_and_execute_expired_purge()

    users_count = mongo.db.users.count_documents({})
    students_count = mongo.db.students.count_documents({})
    rooms_count = mongo.db.rooms.count_documents({})
    expenses_count = mongo.db.monthly_expenses.count_documents({})
    reductions_count = mongo.db.reductions.count_documents({})
    audits_count = mongo.db.audit_logs.count_documents({})
    emails_count = mongo.db.email_logs.count_documents({})
    rotations_count = mongo.db.mess_rotations.count_documents({})

    purge_rec = mongo.db.system_purge.find_one({"status": "scheduled"})
    purge_info = None
    if purge_rec:
        now_utc = datetime.now(timezone.utc)
        purge_at = purge_rec.get("purge_at")
        if purge_at and purge_at.tzinfo is None:
            purge_at = purge_at.replace(tzinfo=timezone.utc)
        
        remaining_seconds = max(0, int((purge_at - now_utc).total_seconds())) if purge_at else 0
        purge_info = {
            "scheduled": True,
            "scheduled_at": purge_rec.get("scheduled_at").isoformat() if purge_rec.get("scheduled_at") else None,
            "purge_at": purge_at.isoformat() if purge_at else None,
            "requested_by": purge_rec.get("requested_by"),
            "remaining_seconds": remaining_seconds,
            "remaining_hours": round(remaining_seconds / 3600, 1),
            "remaining_days": round(remaining_seconds / 86400, 2)
        }

    return success_response({
        "counts": {
            "users": users_count,
            "students": students_count,
            "rooms": rooms_count,
            "expenses": expenses_count,
            "reductions": reductions_count,
            "audit_logs": audits_count,
            "email_logs": emails_count,
            "rotations": rotations_count
        },
        "purge_info": purge_info
    })

# -------------------------------------------------------------
# EXPORT COMPLETE DATABASE AS EXCEL (.xlsx)
# -------------------------------------------------------------
@storage_bp.route("/export.xlsx", methods=["GET"])
@jwt_required
@roles_required("admin")
def export_database_excel():
    """Generate and download a comprehensive multi-sheet Excel workbook of all database records."""
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    header_fill = PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid") # Royal Blue
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    data_font = Font(name="Calibri", size=10)
    border_thin = Side(style='thin', color="CBD5E1")
    cell_border = Border(left=border_thin, right=border_thin, top=border_thin, bottom=border_thin)

    def clean_excel_val(val):
        if val is None:
            return ""
        from bson.decimal128 import Decimal128
        from decimal import Decimal
        if isinstance(val, (Decimal128, Decimal)):
            try:
                return float(val.to_decimal() if hasattr(val, 'to_decimal') else val)
            except Exception:
                return float(str(val))
        if isinstance(val, ObjectId):
            return str(val)
        if isinstance(val, datetime):
            return val.strftime("%Y-%m-%d %H:%M:%S")
        return val

    def style_sheet(ws, headers, rows):
        ws.append(headers)
        for col_idx, cell in enumerate(ws[1], start=1):
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = cell_border
        
        for r_idx, row in enumerate(rows, start=2):
            clean_row = [clean_excel_val(v) for v in row]
            ws.append(clean_row)
            for col_idx in range(1, len(clean_row) + 1):
                c = ws.cell(row=r_idx, column=col_idx)
                if c.data_type == "f":
                    # openpyxl stores any string starting with "=" as a formula; user-entered
                    # text (names, descriptions) must never execute in the admin's spreadsheet.
                    c.data_type = "s"
                c.font = data_font
                c.border = cell_border
                c.alignment = Alignment(vertical="center")

        # Auto-adjust column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    # Sheet 1: Users
    ws_users = wb.create_sheet(title="Users & Roles")
    users = list(mongo.db.users.find({}, {"password_hash": 0}).sort("created_at", -1))
    user_rows = []
    for u in users:
        user_rows.append([
            str(u.get("_id", "")),
            u.get("name", ""),
            u.get("email", ""),
            u.get("original_email", ""),
            u.get("role", ""),
            u.get("assigned_room") or "",
            "Active" if u.get("is_active", True) else "Inactive",
            "Student Admin" if u.get("is_student_admin") else "Staff/Standard",
            u.get("phone", "") or "",
            str(u.get("created_at", ""))
        ])
    style_sheet(ws_users, ["User ID", "Name", "Login Email", "Original / Contact Email", "Role", "Assigned Room", "Status", "Admin Type", "Phone", "Created Date"], user_rows)

    # Sheet 2: Students
    ws_students = wb.create_sheet(title="Students Registry")
    students = list(mongo.db.students.find({}).sort("student_id", 1))
    student_rows = []
    for s in students:
        student_rows.append([
            s.get("student_id", ""),
            s.get("name", ""),
            s.get("email", ""),
            s.get("mobile", ""),
            s.get("hostel_room_number", ""),
            clean_num(s.get("monthly_rent", 0)),
            s.get("account_status", ""),
            str(s.get("created_at", ""))
        ])
    style_sheet(ws_students, ["Student ID", "Full Name", "Email Address", "Mobile Number", "Room Number", "Monthly Rent (INR)", "Status", "Enrolled Date"], student_rows)

    # Sheet 3: Mess Rooms
    ws_rooms = wb.create_sheet(title="Mess Rooms (19)")
    rooms = list(mongo.db.rooms.find({}).sort("room_number", 1))
    room_rows = []
    for rm in rooms:
        room_rows.append([
            rm.get("room_number", ""),
            rm.get("floor", ""),
            rm.get("mess_rep_email", ""),
            "Active Mess Room" if rm.get("is_current_active") else "Inactive",
            clean_num(rm.get("monthly_rent", 1200))
        ])
    style_sheet(ws_rooms, ["Room Number", "Floor", "Representative Email", "Current Rotation Status", "Room Rent (INR)"], room_rows)

    # Sheet 4: Expenses
    ws_expenses = wb.create_sheet(title="Monthly Expenses")
    expenses = list(mongo.db.monthly_expenses.find({}).sort("expense_date", -1))
    expense_rows = []
    for exp in expenses:
        expense_rows.append([
            str(exp.get("_id", "")),
            exp.get("billing_period", ""),
            exp.get("expense_date", ""),
            exp.get("room_number", ""),
            exp.get("category", ""),
            exp.get("description", "") or "—",
            clean_num(exp.get("amount", 0)),
            exp.get("created_by", ""),
            "Verified" if exp.get("attachment") else "Voucher"
        ])
    style_sheet(ws_expenses, ["Expense ID", "Billing Month", "Date", "Mess Room", "Category", "Description", "Amount (INR)", "Recorded By", "Bill Uploaded"], expense_rows)

    # Sheet 5: Reductions
    ws_reductions = wb.create_sheet(title="Reductions")
    reductions = list(mongo.db.reductions.find({}).sort("submitted_at", -1))
    reduction_rows = []
    for r in reductions:
        reduction_rows.append([
            str(r.get("_id", "")),
            r.get("student_id", ""),
            r.get("student_name", ""),
            r.get("billing_period", ""),
            r.get("from_date", ""),
            r.get("to_date", ""),
            r.get("total_days", 0),
            r.get("reason", ""),
            r.get("status", "").upper(),
            r.get("decided_by", "") or "—",
            r.get("remarks", "") or "—"
        ])
    style_sheet(ws_reductions, ["Request ID", "Student ID", "Student Name", "Billing Month", "From Date", "To Date", "Days", "Reason", "Status", "Decided By", "Remarks"], reduction_rows)

    # Sheet 6: Audit Logs
    ws_audits = wb.create_sheet(title="Audit Trail Logs")
    audits = list(mongo.db.audit_logs.find({}).sort("timestamp", -1).limit(1000))
    audit_rows = []
    for a in audits:
        audit_rows.append([
            str(a.get("timestamp", "")),
            a.get("actor", ""),
            a.get("actor_role", ""),
            a.get("action", ""),
            a.get("target_type", "") or "",
            str(a.get("target_id", "") or ""),
            a.get("ip_address", "") or "",
            a.get("remarks", "") or ""
        ])
    style_sheet(ws_audits, ["Timestamp (UTC)", "Actor", "Actor Role", "Action Executed", "Target Type", "Target ID", "IP Address", "Remarks"], audit_rows)

    # Save to buffer
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    now_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"GBH_Complete_Database_{now_tag}.xlsx"

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="DATABASE_EXPORTED_EXCEL",
        target_type="database",
        target_id="all",
        remarks=f"Complete institutional database exported to Excel ({filename})",
        ip_address=request.remote_addr or ""
    )

    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename
    )

# -------------------------------------------------------------
# EXPORT COMPLETE DATABASE AS PDF (.pdf)
# -------------------------------------------------------------
@storage_bp.route("/export.pdf", methods=["GET"])
@jwt_required
@roles_required("admin")
def export_database_pdf():
    """Generate and download a comprehensive executive PDF master archive."""
    styles = getSampleStyleSheet()
    
    ROYAL_BLUE = colors.HexColor('#1d4ed8')
    NAVY_TEXT = colors.HexColor('#1e3a8a')
    DARK_SLATE = colors.HexColor('#0f172a')
    MUTED_SLATE = colors.HexColor('#475569')
    LIGHT_BLUE = colors.HexColor('#eff6ff')
    SOFT_SLATE = colors.HexColor('#f1f5f9')
    LIGHT_BG = colors.HexColor('#f8fafc')
    BORDER_COLOR = colors.HexColor('#cbd5e1')
    HEADER_RULE = colors.HexColor('#93c5fd')
    LIGHT_BORDER = colors.HexColor('#e2e8f0')

    styles.add(ParagraphStyle(name='ArchiveBannerTitle', fontName='Helvetica-Bold', fontSize=15, leading=19, textColor=DARK_SLATE))
    styles.add(ParagraphStyle(name='ArchiveBannerSub', fontName='Helvetica', fontSize=9, leading=12, textColor=MUTED_SLATE))
    styles.add(ParagraphStyle(name='ArchiveSection', fontName='Helvetica-Bold', fontSize=10.5, leading=14, textColor=NAVY_TEXT))
    styles.add(ParagraphStyle(name='ArchiveHeader', fontName='Helvetica-Bold', fontSize=8, leading=10, textColor=NAVY_TEXT))
    styles.add(ParagraphStyle(name='ArchiveHeaderCenter', fontName='Helvetica-Bold', fontSize=8, leading=10, textColor=NAVY_TEXT, alignment=1))
    styles.add(ParagraphStyle(name='ArchiveCell', fontName='Helvetica', fontSize=7.5, leading=9.5, textColor=DARK_SLATE))
    styles.add(ParagraphStyle(name='ArchiveCellBold', fontName='Helvetica-Bold', fontSize=7.5, leading=9.5, textColor=DARK_SLATE))
    styles.add(ParagraphStyle(name='ArchiveCellCenter', fontName='Helvetica', fontSize=7.5, leading=9.5, textColor=DARK_SLATE, alignment=1))
    styles.add(ParagraphStyle(name='ArchiveFooter', fontName='Helvetica', fontSize=7, leading=9, textColor=MUTED_SLATE, alignment=1))

    story = []

    # 1. Top Banner (Clean Light Theme)
    banner_data = [
        [
            Paragraph("<b>GORE BHATTA HAVYAKA HOSTEL (GBH)</b>", styles['ArchiveBannerTitle']),
            Paragraph("<font color='#1d4ed8'><b>GBH ARCHIVE</b></font>", styles['ArchiveBannerTitle'])
        ],
        [
            Paragraph("COMPLETE MASTER INSTITUTIONAL DATABASE ARCHIVE & AUDIT REPORT", styles['ArchiveBannerSub']),
            Paragraph(datetime.now().strftime("%d/%m/%Y %H:%M"), styles['ArchiveBannerSub'])
        ]
    ]
    t_banner = Table(banner_data, colWidths=[410, 113])
    t_banner.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BLUE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('LINEBELOW', (0, -1), (-1, -1), 1.75, ROYAL_BLUE),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ]))
    story.append(t_banner)
    story.append(Spacer(1, 10))

    # 2. Executive Database Counts Summary Card
    users_cnt = mongo.db.users.count_documents({})
    students_cnt = mongo.db.students.count_documents({})
    rooms_cnt = mongo.db.rooms.count_documents({})
    expenses_cnt = mongo.db.monthly_expenses.count_documents({})
    reductions_cnt = mongo.db.reductions.count_documents({})
    audits_cnt = mongo.db.audit_logs.count_documents({})

    summ_data = [
        [
            Paragraph(f"<b>Registered Users:</b> {users_cnt}", styles['ArchiveCellBold']),
            Paragraph(f"<b>Enrolled Students:</b> {students_cnt}", styles['ArchiveCellBold']),
            Paragraph(f"<b>Mess Rooms:</b> {rooms_cnt}", styles['ArchiveCellBold'])
        ],
        [
            Paragraph(f"<b>Total Expenses:</b> {expenses_cnt}", styles['ArchiveCellBold']),
            Paragraph(f"<b>Reduction Records:</b> {reductions_cnt}", styles['ArchiveCellBold']),
            Paragraph(f"<b>Audit Log Trail:</b> {audits_cnt}", styles['ArchiveCellBold'])
        ]
    ]
    t_summ = Table(summ_data, colWidths=[174, 174, 175])
    t_summ.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_summ)
    story.append(Spacer(1, 10))

    # 3. User Accounts Section
    story.append(Paragraph("<b>1. USER ACCOUNTS & PRIVILEGED CREDENTIALS</b>", styles['ArchiveSection']))
    story.append(Spacer(1, 4))
    user_table = [[
        Paragraph("Name", styles['ArchiveHeader']),
        Paragraph("Login Email", styles['ArchiveHeader']),
        Paragraph("Original / OTP Email", styles['ArchiveHeader']),
        Paragraph("Role", styles['ArchiveHeaderCenter']),
        Paragraph("Status", styles['ArchiveHeaderCenter']),
    ]]
    for u in mongo.db.users.find({}, {"password_hash": 0}).sort("role", 1).limit(40):
        user_table.append([
            Paragraph(_t(u.get("name") or "User", 22), styles['ArchiveCellBold']),
            Paragraph(_t(u.get("email", "")), styles['ArchiveCell']),
            Paragraph(_t(u.get("original_email", "") or u.get("email", "")), styles['ArchiveCell']),
            Paragraph(_t(u.get("role", "")).upper(), styles['ArchiveCellCenter']),
            Paragraph("ACTIVE" if u.get("is_active", True) else "INACTIVE", styles['ArchiveCellCenter'])
        ])
    t_users = Table(user_table, colWidths=[110, 140, 163, 60, 50])
    t_users.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), LIGHT_BLUE),
        ('LINEBELOW', (0, 0), (-1, 0), 0.9, HEADER_RULE),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ('INNERGRID', (0, 1), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t_users)
    story.append(Spacer(1, 12))

    # 4. Students Section
    story.append(Paragraph("<b>2. REGISTERED RESIDENTS ROSTER (SAMPLE)</b>", styles['ArchiveSection']))
    story.append(Spacer(1, 4))
    stu_table = [[
        Paragraph("ID", styles['ArchiveHeader']),
        Paragraph("Full Name", styles['ArchiveHeader']),
        Paragraph("Email Address", styles['ArchiveHeader']),
        Paragraph("Room", styles['ArchiveHeaderCenter']),
        Paragraph("Rent (INR)", styles['ArchiveHeaderCenter']),
        Paragraph("Status", styles['ArchiveHeaderCenter'])
    ]]
    for s in mongo.db.students.find({}).sort("student_id", 1).limit(40):
        stu_table.append([
            Paragraph(_t(s.get("student_id", "")), styles['ArchiveCellBold']),
            Paragraph(_t(s.get("name", ""), 20), styles['ArchiveCell']),
            Paragraph(_t(s.get("email", "")), styles['ArchiveCell']),
            Paragraph(_t(s.get("hostel_room_number", "")), styles['ArchiveCellCenter']),
            Paragraph(f"Rs. {clean_num(s.get('monthly_rent', 0)):,.0f}", styles['ArchiveCellCenter']),
            Paragraph(_t(s.get("account_status", "")).upper(), styles['ArchiveCellCenter'])
        ])
    t_stu = Table(stu_table, colWidths=[75, 115, 178, 45, 55, 55])
    t_stu.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), LIGHT_BLUE),
        ('LINEBELOW', (0, 0), (-1, 0), 0.9, HEADER_RULE),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ('INNERGRID', (0, 1), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t_stu)
    story.append(Spacer(1, 12))

    # 5. Monthly Expenses Section
    story.append(Paragraph("<b>3. RECENT MONTHLY MESS EXPENSES & PROCUREMENTS</b>", styles['ArchiveSection']))
    story.append(Spacer(1, 4))
    exp_table = [[
        Paragraph("Date", styles['ArchiveHeaderCenter']),
        Paragraph("Room", styles['ArchiveHeaderCenter']),
        Paragraph("Category", styles['ArchiveHeader']),
        Paragraph("Description", styles['ArchiveHeader']),
        Paragraph("Amount (INR)", styles['ArchiveHeaderCenter']),
    ]]
    for exp in mongo.db.monthly_expenses.find({}).sort("expense_date", -1).limit(35):
        exp_table.append([
            Paragraph(_t(exp.get("expense_date", "")), styles['ArchiveCellCenter']),
            Paragraph(f"R-{_t(exp.get('room_number', ''))}", styles['ArchiveCellCenter']),
            Paragraph(_t(exp.get("category", ""), 18), styles['ArchiveCellBold']),
            Paragraph(_t(exp.get("description") or "—", 35), styles['ArchiveCell']),
            Paragraph(f"Rs. {clean_num(exp.get('amount', 0)):,.2f}", styles['ArchiveCellCenter'])
        ])
    t_exp = Table(exp_table, colWidths=[65, 45, 100, 213, 100])
    t_exp.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), SOFT_SLATE),
        ('LINEBELOW', (0, 0), (-1, 0), 0.9, BORDER_COLOR),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ('INNERGRID', (0, 1), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t_exp)
    story.append(Spacer(1, 12))

    # 6. Audit Logs Section
    story.append(Paragraph("<b>4. CRITICAL SECURITY AUDIT LOGS TRAIL</b>", styles['ArchiveSection']))
    story.append(Spacer(1, 4))
    aud_table = [[
        Paragraph("Timestamp", styles['ArchiveHeader']),
        Paragraph("Actor", styles['ArchiveHeader']),
        Paragraph("Action Executed", styles['ArchiveHeader']),
        Paragraph("Target", styles['ArchiveHeader']),
    ]]
    for a in mongo.db.audit_logs.find({}).sort("timestamp", -1).limit(30):
        t_str = str(a.get("timestamp", ""))[:19]
        aud_table.append([
            Paragraph(t_str, styles['ArchiveCell']),
            Paragraph(_t(a.get("actor", ""), 25), styles['ArchiveCellBold']),
            Paragraph(_t(a.get("action", ""), 28), styles['ArchiveCell']),
            Paragraph(_t(a.get("target_id", ""), 20), styles['ArchiveCell'])
        ])
    t_aud = Table(aud_table, colWidths=[110, 140, 163, 110])
    t_aud.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), SOFT_SLATE),
        ('LINEBELOW', (0, 0), (-1, 0), 0.9, BORDER_COLOR),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ('INNERGRID', (0, 1), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t_aud)
    story.append(Spacer(1, 18))

    # Signatures & Verification
    sig_data = [
        [
            Paragraph("____________________________________________<br/><b>Mess Representative / Accountant</b>", styles['ArchiveCellCenter']),
            Paragraph("____________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['ArchiveCellCenter'])
        ]
    ]
    story.append(Table(sig_data, colWidths=[261, 262]))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=4))
    story.append(Paragraph(
        "Gore Bhatta Havyaka Hostel (GBH) &bull; Master Database Archive &bull; Comprehensive Snapshot",
        styles['ArchiveFooter']
    ))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    doc.build(story)
    buf.seek(0)

    now_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"GBH_Complete_Archive_{now_tag}.pdf"

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="DATABASE_EXPORTED_PDF",
        target_type="database",
        target_id="all",
        remarks=f"Complete institutional database exported to PDF ({filename})",
        ip_address=request.remote_addr or ""
    )

    return send_file(
        buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename
    )

# -------------------------------------------------------------
# PURGE VERIFICATION OTP DISPATCH
# -------------------------------------------------------------
@storage_bp.route("/purge-otp", methods=["POST"])
@jwt_required
@roles_required("admin")
def dispatch_purge_otp():
    """Dispatch strict verification OTP to administrator's real email before scheduling permanent purge."""
    user = g.current_user
    db_user = mongo.db.users.find_one({"email": user["email"]})
    if not db_user:
        return error_response("Administrator user account not found.", 404)

    target_email = db_user.get("original_email") or db_user.get("email")
    if not target_email or "@ghb.admin" in target_email or "@gbh.admin" in target_email:
        target_email = Config.ADMIN_EMAIL
    if not target_email:
        return error_response(
            "No personal e-mail is on record for this administrator and ADMIN_EMAIL is not configured, "
            "so the purge authorization code cannot be delivered.", 400
        )

    session_id = str(uuid.uuid4())
    otp = generate_otp(6)
    hashed_otp = hash_otp(otp, session_id)
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(minutes=Config.OTP_EXPIRY_MINUTES)

    mongo.db.otp_verifications.insert_one({
        "session_id": session_id,
        "purpose": "system_data_purge",
        "target_email": target_email,
        "admin_email": user["email"],
        "hashed_otp": hashed_otp,
        "attempts": 0,
        "max_attempts": 3,
        "expires_at": expires_at,
        "is_verified": False,
        "created_at": now_utc
    })

    admin_name = db_user.get("name", "Administrator")
    html_content = f"""
    <p>Dear {esc(admin_name)},</p>
    <div style="background-color: #fee2e2; border-left: 4px solid #dc2626; padding: 12px; margin: 15px 0;">
      <strong style="color: #991b1b;">CRITICAL ACTION: SYSTEM DATA PURGE REQUEST</strong>
      <p style="margin: 5px 0 0; color: #7f1d1d; font-size: 13px;">
        A request has been initiated to schedule a complete permanent wipe of all Gore Bhatta Havyaka Hostel (GBH) portal records.
      </p>
    </div>
    <p>Your one-time verification authorization code is:</p>
    <div class="otp-box" style="font-size: 26px; font-weight: bold; letter-spacing: 5px; color: #b91c1c;">{otp}</div>
    <p>This authorization code is valid for <strong>{Config.OTP_EXPIRY_MINUTES} minutes</strong>.</p>
    <p>If you did not initiate this system purge, change your administrator credentials immediately.</p>
    """
    # The code is the second factor protecting a full data wipe: it must travel by e-mail only.
    # Copying it into the requester's in-app notifications let anyone holding the admin
    # session read it and schedule the purge.
    send_email(target_email, "CRITICAL: GBH System Data Purge Authorization OTP", get_base_email_template("Data Purge Authorization", html_content))

    masked = target_email
    if "@" in target_email:
        p = target_email.split("@")
        masked = (p[0][0] + "***" + p[0][-1] if len(p[0]) > 1 else p[0] + "***") + "@" + p[1]

    return success_response({
        "session_id": session_id,
        "sent_to": masked,
    }, f"Critical authorization OTP has been dispatched to {masked}.")

# -------------------------------------------------------------
# SCHEDULE 3-DAY PERMANENT SYSTEM PURGE
# -------------------------------------------------------------
@storage_bp.route("/schedule-purge", methods=["POST"])
@jwt_required
@roles_required("admin")
def schedule_system_purge():
    """
    Authorize and schedule permanent data deletion after a 3-day grace period.
    Master Admin (admin@gbh.local) authorizes with their login password (no OTP).
    Other admins authorize via 6-digit email OTP.
    """
    data = request.get_json(silent=True) or {}
    now_utc = datetime.now(timezone.utc)
    caller_email = (g.current_user.get("email") or "").strip().lower()
    is_master_admin = caller_email == "admin@gbh.local"
    password = data.get("password")

    if password is not None:
        if not is_master_admin:
            return error_response("Password-only purge authorization is restricted to the Master Administrator. Please use OTP verification.", 403)
        if not isinstance(password, str) or not password:
            return error_response("Master Administrator login password is required.", 400)
        db_user = mongo.db.users.find_one({"email": g.current_user["email"]})
        if not db_user or not verify_password(db_user.get("password_hash", ""), password):
            return error_response("Invalid Master Administrator login password.", 401)
    else:
        session_id = data.get("session_id", "").strip()
        otp = data.get("otp", "").strip()

        if not session_id or not otp:
            if is_master_admin:
                return error_response("Master Administrator login password is required.", 400)
            return error_response("Session ID and verification OTP are required.", 400)

        verification = mongo.db.otp_verifications.find_one({
            "session_id": session_id,
            "purpose": "system_data_purge",
            "admin_email": g.current_user["email"],
            "is_verified": False,
            "expires_at": {"$gt": now_utc}
        })
        if not verification:
            return error_response("Invalid or expired verification session.", 400)

        if verification.get("attempts", 0) >= verification.get("max_attempts", 3):
            return error_response("Maximum OTP verification attempts exceeded. Please request a new authorization code.", 400)

        if not verify_otp_hash(otp, session_id, verification["hashed_otp"]):
            mongo.db.otp_verifications.update_one({"_id": verification["_id"]}, {"$inc": {"attempts": 1}})
            return error_response("Invalid verification authorization OTP.", 400)

        # Valid OTP: Invalidate session
        mongo.db.otp_verifications.update_one({"_id": verification["_id"]}, {"$set": {"is_verified": True}})

    # Schedule permanent purge 3 days from now
    purge_at = now_utc + timedelta(days=3)

    mongo.db.system_purge.update_many({"status": "scheduled"}, {"$set": {"status": "superseded"}})
    purge_doc = {
        "status": "scheduled",
        "requested_by": g.current_user["email"],
        "scheduled_at": now_utc,
        "purge_at": purge_at,
        "created_at": now_utc
    }
    insert_res = mongo.db.system_purge.insert_one(purge_doc)

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="SYSTEM_PURGE_SCHEDULED_3_DAYS",
        target_type="database",
        target_id=str(insert_res.inserted_id),
        new_values={"purge_at": purge_at.isoformat(), "grace_period_days": 3},
        remarks="Permanent system wipe scheduled. All records will be permanently deleted after 3 days.",
        ip_address=request.remote_addr or ""
    )

    purge_date_str = purge_at.strftime("%d/%m/%Y %I:%M %p UTC")
    return success_response({
        "purge_id": str(insert_res.inserted_id),
        "scheduled_at": now_utc.isoformat(),
        "purge_at": purge_at.isoformat(),
        "purge_date_formatted": purge_date_str,
        "remaining_hours": 72.0
    }, f"System purge verified and scheduled. All data will be permanently wiped on {purge_date_str} (in 3 days).")

# -------------------------------------------------------------
# CANCEL / ABORT SCHEDULED PURGE
# -------------------------------------------------------------
@storage_bp.route("/cancel-purge", methods=["POST"])
@jwt_required
@roles_required("admin")
def cancel_system_purge():
    """Cancel a scheduled system purge before the 3-day grace period expires."""
    active_purge = mongo.db.system_purge.find_one({"status": "scheduled"})
    if not active_purge:
        return error_response("No active scheduled purge found to cancel.", 404)

    now_utc = datetime.now(timezone.utc)
    mongo.db.system_purge.update_one(
        {"_id": active_purge["_id"]},
        {"$set": {"status": "cancelled", "cancelled_by": g.current_user["email"], "cancelled_at": now_utc}}
    )

    log_audit_event(
        actor=g.current_user["email"],
        actor_role="admin",
        action="SYSTEM_PURGE_CANCELLED",
        target_type="database",
        target_id=str(active_purge["_id"]),
        remarks="Scheduled 3-day system purge aborted by administrator.",
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Scheduled system purge successfully aborted. All portal data remains safe and preserved.")
