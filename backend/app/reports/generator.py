import io
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from app.common.decimal_util import format_inr, to_decimal

class NumberedCanvas:
    """Canvas that draws footer with page numbers."""
    def __init__(self, *args, **kwargs):
        pass

def get_base_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='GBHTitle',
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#0f172a'),
        alignment=1 # Center
    ))
    styles.add(ParagraphStyle(
        name='GBHSubtitle',
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#475569'),
        alignment=1 # Center
    ))
    styles.add(ParagraphStyle(
        name='ReportHeader',
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#1e3a8a')
    ))
    styles.add(ParagraphStyle(
        name='TableHeader',
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.white
    ))
    styles.add(ParagraphStyle(
        name='TableCell',
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        textColor=colors.HexColor('#1e293b')
    ))
    styles.add(ParagraphStyle(
        name='TableCellBold',
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.HexColor('#0f172a')
    ))
    return styles

def build_pdf_buffer(story):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    doc.build(story)
    buf.seek(0)
    return buf

def generate_student_list_pdf(students, hostel_name="GBH Hostel"):
    styles = get_base_styles()
    story = []

    # Header
    story.append(Paragraph("GBH", styles['GBHTitle']))
    story.append(Paragraph(f"{hostel_name} — Student Roster", styles['GBHSubtitle']))
    story.append(Paragraph(f"Generated On: {datetime.now().strftime('%d %B %Y, %I:%M %p')}", styles['TableCell']))
    story.append(Spacer(1, 15))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#cbd5e1')))
    story.append(Spacer(1, 15))

    # Table
    table_data = [[
        Paragraph("Student ID", styles['TableHeader']),
        Paragraph("Name", styles['TableHeader']),
        Paragraph("Email", styles['TableHeader']),
        Paragraph("Mobile", styles['TableHeader']),
        Paragraph("Room", styles['TableHeader']),
        Paragraph("Rent (INR)", styles['TableHeader']),
        Paragraph("Status", styles['TableHeader'])
    ]]

    for s in students:
        table_data.append([
            Paragraph(s.get("student_id", ""), styles['TableCell']),
            Paragraph(s.get("name", ""), styles['TableCellBold']),
            Paragraph(s.get("email", ""), styles['TableCell']),
            Paragraph(s.get("mobile", ""), styles['TableCell']),
            Paragraph(str(s.get("hostel_room_number", "")), styles['TableCell']),
            Paragraph(format_inr(s.get("monthly_rent")), styles['TableCell']),
            Paragraph(s.get("account_status", "").upper(), styles['TableCell'])
        ])

    t = Table(table_data, colWidths=[80, 100, 120, 75, 45, 60, 50])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    story.append(t)
    return build_pdf_buffer(story)

def generate_reductions_pdf(reductions, billing_period, hostel_name="GBH Hostel"):
    styles = get_base_styles()
    story = []

    story.append(Paragraph("GBH", styles['GBHTitle']))
    story.append(Paragraph(f"{hostel_name} — Mess Reduction Report", styles['GBHSubtitle']))
    story.append(Paragraph(f"Billing Period: {billing_period} | Generated: {datetime.now().strftime('%d %B %Y')}", styles['TableCell']))
    story.append(Spacer(1, 15))

    table_data = [[
        Paragraph("Student ID", styles['TableHeader']),
        Paragraph("Name", styles['TableHeader']),
        Paragraph("From Date", styles['TableHeader']),
        Paragraph("To Date", styles['TableHeader']),
        Paragraph("Days", styles['TableHeader']),
        Paragraph("Status", styles['TableHeader']),
        Paragraph("Reason", styles['TableHeader']),
        Paragraph("Remarks", styles['TableHeader'])
    ]]

    for r in reductions:
        status_color = '#15803d' if r.get('status') == 'approved' else ('#b91c1c' if r.get('status') == 'rejected' else '#b45309')
        status_style = ParagraphStyle(name='Status', parent=styles['TableCellBold'], textColor=colors.HexColor(status_color))
        
        table_data.append([
            Paragraph(r.get("student_id", ""), styles['TableCell']),
            Paragraph(r.get("student_name", ""), styles['TableCellBold']),
            Paragraph(r.get("from_date", ""), styles['TableCell']),
            Paragraph(r.get("to_date", ""), styles['TableCell']),
            Paragraph(str(r.get("total_days", 0)), styles['TableCellBold']),
            Paragraph(r.get("status", "").upper(), status_style),
            Paragraph(r.get("reason", "")[:30], styles['TableCell']),
            Paragraph((r.get("remarks") or "")[:25], styles['TableCell'])
        ])

    t = Table(table_data, colWidths=[70, 95, 65, 65, 35, 60, 80, 60])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    story.append(t)
    return build_pdf_buffer(story)

def generate_expenses_pdf(expenses, summary, room_number, billing_period, hostel_name="GBH Hostel"):
    styles = get_base_styles()
    story = []

    story.append(Paragraph("GBH", styles['GBHTitle']))
    story.append(Paragraph(f"{hostel_name} — Monthly Expense Report", styles['GBHSubtitle']))
    story.append(Paragraph(f"Active Mess Room: {room_number} | Billing Month: {billing_period}", styles['ReportHeader']))
    story.append(Spacer(1, 10))

    # Summary box
    summary_data = [
        [
            Paragraph("Total Entries", styles['TableHeader']),
            Paragraph("Uploaded Bills", styles['TableHeader']),
            Paragraph("Grand Total Amount (INR)", styles['TableHeader'])
        ],
        [
            Paragraph(str(summary.get("total_entries", 0)), styles['TableCellBold']),
            Paragraph(str(summary.get("uploaded_bills_count", 0)), styles['TableCellBold']),
            Paragraph(f"₹ {summary.get('formatted_total_amount', '0.00')}", styles['TableCellBold'])
        ]
    ]
    st = Table(summary_data, colWidths=[150, 150, 230])
    st.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f1f5f9')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6)
    ]))
    story.append(st)
    story.append(Spacer(1, 15))

    # Expenses Table
    table_data = [[
        Paragraph("Date", styles['TableHeader']),
        Paragraph("Category", styles['TableHeader']),
        Paragraph("Description", styles['TableHeader']),
        Paragraph("Amount (INR)", styles['TableHeader']),
        Paragraph("Bill Attached", styles['TableHeader'])
    ]]

    for e in expenses:
        table_data.append([
            Paragraph(e.get("expense_date", ""), styles['TableCell']),
            Paragraph(e.get("category", ""), styles['TableCellBold']),
            Paragraph(e.get("description", ""), styles['TableCell']),
            Paragraph(format_inr(e.get("amount")), styles['TableCellBold']),
            Paragraph("YES" if e.get("attachment") else "NO", styles['TableCell'])
        ])

    et = Table(table_data, colWidths=[70, 120, 200, 80, 60])
    et.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    story.append(et)
    story.append(Spacer(1, 15))

    # Category Breakdown
    cat_data = [[Paragraph("Category Breakdown", styles['TableHeader']), Paragraph("Total (INR)", styles['TableHeader'])]]
    for cat, amt in summary.get("category_totals", {}).items():
        cat_data.append([
            Paragraph(cat, styles['TableCell']),
            Paragraph(f"₹ {format_inr(amt)}", styles['TableCellBold'])
        ])
    ct = Table(cat_data, colWidths=[350, 180])
    ct.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#334155')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4)
    ]))
    story.append(ct)

    return build_pdf_buffer(story)

def generate_expense_receipt_pdf(expense: dict, hostel_name: str = "Govt Boys Hostel (GBH)") -> io.BytesIO:
    styles = get_base_styles()
    story = []

    # Title & Header
    story.append(Paragraph(f"<b>{hostel_name}</b>", styles['GBHTitle']))
    story.append(Paragraph("GBH HOSTEL MESS MANAGEMENT SYSTEM", styles['GBHSubtitle']))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284c7'), spaceAfter=15))

    story.append(Paragraph("OFFICIAL EXPENSE PAYMENT VOUCHER / RECEIPT", styles['ReportHeader']))
    story.append(Spacer(1, 10))

    exp_id = str(expense.get("_id", expense.get("id", "")))
    voucher_no = f"GBH-REC-{exp_id[:8].upper()}" if exp_id else "GBH-REC-OFFICIAL"
    amt_formatted = format_inr(expense.get("amount", "0.00"))

    # Meta Table
    meta_data = [
        [Paragraph("<b>Voucher / Receipt No:</b>", styles['TableCellBold']), Paragraph(voucher_no, styles['TableCellBold']),
         Paragraph("<b>Date of Expense:</b>", styles['TableCellBold']), Paragraph(str(expense.get("expense_date", "")), styles['TableCell'])],
        [Paragraph("<b>Mess Room:</b>", styles['TableCellBold']), Paragraph(f"Room {expense.get('room_number', '')}", styles['TableCell']),
         Paragraph("<b>Billing Month:</b>", styles['TableCellBold']), Paragraph(str(expense.get("billing_period", "")), styles['TableCell'])],
        [Paragraph("<b>Category:</b>", styles['TableCellBold']), Paragraph(str(expense.get("category", "")), styles['TableCellBold']),
         Paragraph("<b>Recorded By:</b>", styles['TableCellBold']), Paragraph(str(expense.get("created_by", "Mess Representative")), styles['TableCell'])],
    ]
    t_meta = Table(meta_data, colWidths=[120, 150, 110, 150])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 15))

    # Description & Details
    detail_data = [
        [Paragraph("Itemized Particulars / Description", styles['TableHeader']), Paragraph("Total Amount (INR)", styles['TableHeader'])],
        [
            Paragraph(f"<b>{expense.get('category', '')}</b><br/><br/>{expense.get('description', '')}", styles['TableCell']),
            Paragraph(f"<font size=14 color='#16a34a'><b>₹ {amt_formatted}</b></font>", styles['TableCellBold'])
        ]
    ]
    t_detail = Table(detail_data, colWidths=[380, 150])
    t_detail.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#0f172a')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 1), (1, 1), 'CENTER'),
    ]))
    story.append(t_detail)
    story.append(Spacer(1, 15))

    # Attachment note
    has_bill = "YES - Supporting Invoice Verified & Uploaded" if expense.get("attachment") else "NO - Cash memo / direct voucher"
    att_table = Table([[
        Paragraph(f"<b>Supporting Bill Attachment:</b> {has_bill}", styles['TableCell'])
    ]], colWidths=[530])
    att_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f1f5f9')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(att_table)
    story.append(Spacer(1, 35))

    # Signatures
    sig_data = [
        [Paragraph("________________________________________<br/><b>Mess Room Representative</b>", styles['GBHSubtitle']),
         Paragraph("________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['GBHSubtitle'])]
    ]
    t_sig = Table(sig_data, colWidths=[265, 265])
    story.append(t_sig)

    return build_pdf_buffer(story)

def generate_bill_sheet_pdf(bill_data: dict, hostel_name: str = "Govt Boys Hostel (GBH)") -> io.BytesIO:
    """Generate official institutional monthly mess and rent bill sheet PDF."""
    story = []
    styles = get_base_styles()
    period = bill_data.get("period", "")
    summary = bill_data.get("summary", {})
    rules = bill_data.get("payment_rules", {})

    # Title & Subtitle
    story.append(Paragraph(hostel_name, styles['GBHTitle']))
    story.append(Paragraph(f"Monthly Mess & Rent Bill Sheet &bull; Billing Period: {period}", styles['GBHSubtitle']))
    story.append(Spacer(1, 10))

    # Executive Summary Card
    summ_table_data = [
        [
            Paragraph(f"<b>Total Food Cost:</b> ₹ {summary.get('total_food_cost', 0):,.2f}", styles['TableCell']),
            Paragraph(f"<b>Total Common Cost:</b> ₹ {summary.get('total_common_cost', 0):,.2f}", styles['TableCell']),
            Paragraph(f"<b>Grand Expenses:</b> ₹ {summary.get('grand_total_expenses', 0):,.2f}", styles['TableCellBold']),
        ],
        [
            Paragraph(f"<b>Total Student-Days:</b> {bill_data.get('total_student_days', 0)}", styles['TableCell']),
            Paragraph(f"<b>M.P.D (Food/Day):</b> ₹ {summary.get('mpd', 0):,.2f}", styles['TableCellBold']),
            Paragraph(f"<b>Common Charge/Student:</b> ₹ {summary.get('common_charge', 0):,.2f}", styles['TableCellBold']),
        ],
        [
            Paragraph(f"<b>Due Date:</b> {rules.get('due_date_formatted', '10th of next month')}", styles['TableCell']),
            Paragraph(f"<b>Payable To:</b> {rules.get('payable_to', 'R S Hegde')}", styles['TableCell']),
            Paragraph(f"<b>Fine:</b> ₹10/day (11th-15th), ₹20/day after 15th", styles['TableCell'])
        ]
    ]
    t_summ = Table(summ_table_data, colWidths=[175, 175, 180])
    t_summ.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#0284c7')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_summ)
    story.append(Spacer(1, 10))

    # Student Table Header
    table_data = [
        [
            Paragraph("S.N", styles['TableHeader']),
            Paragraph("Student Name", styles['TableHeader']),
            Paragraph("Room", styles['TableHeader']),
            Paragraph("In Mth", styles['TableHeader']),
            Paragraph("Red", styles['TableHeader']),
            Paragraph("Pres", styles['TableHeader']),
            Paragraph("M.P.D", styles['TableHeader']),
            Paragraph("Common", styles['TableHeader']),
            Paragraph("Mess Bill", styles['TableHeader']),
            Paragraph("Rent", styles['TableHeader']),
            Paragraph("Total", styles['TableHeader']),
        ]
    ]

    # Student Rows
    students = bill_data.get("students", [])
    for s in students:
        table_data.append([
            Paragraph(str(s.get("sn", "")), styles['TableCell']),
            Paragraph(s.get("name", "")[:20], styles['TableCellBold']),
            Paragraph(str(s.get("hostel_room_number", "")), styles['TableCell']),
            Paragraph(str(s.get("days_in_month", "")), styles['TableCell']),
            Paragraph(str(s.get("reduction_days", "")), styles['TableCell']),
            Paragraph(str(s.get("days_present", "")), styles['TableCell']),
            Paragraph(f"₹{s.get('mpd', 0):.2f}", styles['TableCell']),
            Paragraph(f"₹{s.get('common_cost', 0):.2f}", styles['TableCell']),
            Paragraph(f"<b>₹{s.get('mess_bill', 0):,}</b>", styles['TableCell']),
            Paragraph(f"₹{s.get('room_rent', 0):,.0f}", styles['TableCell']),
            Paragraph(f"<b>₹{s.get('total_payable', 0):,.0f}</b>", styles['TableCellBold']),
        ])

    # Total Row
    table_data.append([
        Paragraph("TOTAL", styles['TableHeader']),
        Paragraph(f"{len(students)} Students", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph(str(bill_data.get("total_student_days", 0)), styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph(f"₹{summary.get('sum_mess_bills', 0):,.0f}", styles['TableHeader']),
        Paragraph(f"₹{summary.get('sum_rent_bills', 0):,.0f}", styles['TableHeader']),
        Paragraph(f"₹{summary.get('grand_total_payable', 0):,.0f}", styles['TableHeader']),
    ])

    col_widths = [24, 110, 32, 38, 32, 38, 44, 48, 52, 48, 64]
    t_students = Table(table_data, colWidths=col_widths, repeatRows=1)
    t_students.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0284c7')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#0f172a')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f8fafc')]),
    ]))
    story.append(t_students)
    story.append(Spacer(1, 25))

    # Dual Signature Line
    sig_data = [
        [Paragraph("________________________________________<br/><b>Mess Representative / Accountant</b>", styles['GBHSubtitle']),
         Paragraph("________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['GBHSubtitle'])]
    ]
    story.append(Table(sig_data, colWidths=[265, 265]))

    return build_pdf_buffer(story)

def generate_student_monthly_bill_pdf(student_data: dict, period: str, summary: dict, payment_rules: dict = None, hostel_name: str = "Govt Boys Hostel (GBH)") -> io.BytesIO:
    """Generate official personalized monthly mess and room rent statement PDF for an individual student."""
    styles = get_base_styles()
    story = []
    rules = payment_rules or {}

    # Header
    story.append(Paragraph(f"<b>{hostel_name}</b>", styles['GBHTitle']))
    story.append(Paragraph("GBH HOSTEL MESS MANAGEMENT SYSTEM &bull; OFFICIAL STATEMENT", styles['GBHSubtitle']))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284c7'), spaceAfter=12))

    story.append(Paragraph("INDIVIDUAL MONTHLY MESS & ROOM RENT INVOICE", styles['ReportHeader']))
    story.append(Spacer(1, 10))

    # Student Meta Box
    student_name = student_data.get("name", "Student")
    student_id = student_data.get("student_id", "")
    room_no = student_data.get("hostel_room_number", "")
    due_date = rules.get("due_date_formatted", "10th of next month")

    meta_table_data = [
        [
            Paragraph("<b>Resident Student:</b>", styles['TableCellBold']), Paragraph(f"{student_name} ({student_id})", styles['TableCellBold']),
            Paragraph("<b>Billing Period:</b>", styles['TableCellBold']), Paragraph(f"Month: {period}", styles['TableCell'])
        ],
        [
            Paragraph("<b>Hostel Room:</b>", styles['TableCellBold']), Paragraph(f"Room {room_no}", styles['TableCellBold']),
            Paragraph("<b>Payment Due Date:</b>", styles['TableCellBold']), Paragraph(due_date, styles['TableCellBold'])
        ]
    ]
    t_meta = Table(meta_table_data, colWidths=[110, 160, 110, 150])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 12))

    # Attendance & Cost Summary Row
    days_in_month = student_data.get("days_in_month", 30)
    reduction_days = student_data.get("reduction_days", 0)
    days_present = student_data.get("days_present", 30)
    mpd = summary.get("mpd", student_data.get("mpd", 0.0))

    attend_data = [
        [
            Paragraph("Days in Month", styles['TableHeader']),
            Paragraph("Approved Reductions", styles['TableHeader']),
            Paragraph("Days Present (Billable)", styles['TableHeader']),
            Paragraph("Meal Per Day (M.P.D)", styles['TableHeader'])
        ],
        [
            Paragraph(f"{days_in_month} days", styles['TableCellBold']),
            Paragraph(f"{reduction_days} days", styles['TableCellBold']),
            Paragraph(f"<b>{days_present} days</b>", styles['TableCellBold']),
            Paragraph(f"₹ {mpd:,.2f} / day", styles['TableCellBold'])
        ]
    ]
    t_attend = Table(attend_data, colWidths=[130, 130, 140, 130])
    t_attend.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f1f5f9')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6)
    ]))
    story.append(t_attend)
    story.append(Spacer(1, 14))

    # Itemized Financial Breakdown Table
    food_cost = student_data.get("food_cost", 0.0)
    common_cost = student_data.get("common_cost", 0.0)
    mess_bill = student_data.get("mess_bill", 0.0)
    room_rent = student_data.get("room_rent", 0.0)
    total_payable = student_data.get("total_payable", 0.0)

    breakdown_data = [
        [Paragraph("Particulars / Charge Head", styles['TableHeader']), Paragraph("Calculation Basis", styles['TableHeader']), Paragraph("Amount (INR)", styles['TableHeader'])],
        [Paragraph("<b>Food Cost Share</b>", styles['TableCellBold']), Paragraph(f"{days_present} days present &times; ₹{mpd:.2f} (M.P.D)", styles['TableCell']), Paragraph(f"₹ {food_cost:,.2f}", styles['TableCellBold'])],
        [Paragraph("<b>Common Mess Charge</b>", styles['TableCellBold']), Paragraph("Shared equally across all hostel residents", styles['TableCell']), Paragraph(f"₹ {common_cost:,.2f}", styles['TableCellBold'])],
        [Paragraph("<b>Subtotal (Mess Bill)</b>", styles['TableCellBold']), Paragraph("Food share + Common charge", styles['TableCell']), Paragraph(f"<b>₹ {mess_bill:,.2f}</b>", styles['TableCellBold'])],
        [Paragraph("<b>Fixed Hostel Room Rent</b>", styles['TableCellBold']), Paragraph(f"Monthly room allocation fee (Room {room_no})", styles['TableCell']), Paragraph(f"₹ {room_rent:,.2f}", styles['TableCellBold'])],
        [Paragraph("<b>GRAND TOTAL AMOUNT PAYABLE</b>", styles['TableHeader']), Paragraph("Mess Bill + Room Rent", styles['TableHeader']), Paragraph(f"<b>₹ {total_payable:,.2f}</b>", styles['TableHeader'])],
    ]

    t_breakdown = Table(breakdown_data, colWidths=[200, 200, 130])
    t_breakdown.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#1d4ed8')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f8fafc')])
    ]))
    story.append(t_breakdown)
    story.append(Spacer(1, 14))

    # Hostel Monthly Expenses Overview
    grand_expenses = summary.get("grand_total_expenses", 0.0)
    total_food = summary.get("total_food_cost", 0.0)
    total_common = summary.get("total_common_cost", 0.0)

    hostel_data = [
        [Paragraph("<b>Hostel Expense Overview for Billing Period:</b>", styles['TableCellBold'])],
        [Paragraph(f"Total Recorded Hostel Expenses: <b>₹ {grand_expenses:,.2f}</b> (Food Purchases: <b>₹ {total_food:,.2f}</b> | Common Maintenance & Utilities: <b>₹ {total_common:,.2f}</b>)", styles['TableCell'])],
        [Paragraph(f"<b>Payment Instructions:</b> Please remit the total payable amount of <b>₹ {total_payable:,.2f}</b> on or before <b>{due_date}</b>. Late fine: ₹10/day from 11th-15th, ₹20/day after 15th.", styles['TableCell'])]
    ]
    t_hostel = Table(hostel_data, colWidths=[530])
    t_hostel.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#eff6ff')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#93c5fd')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_hostel)
    story.append(Spacer(1, 28))

    # Signatures
    sig_data = [
        [
            Paragraph("________________________________________<br/><b>Mess Representative</b>", styles['GBHSubtitle']),
            Paragraph("________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['GBHSubtitle'])
        ]
    ]
    story.append(Table(sig_data, colWidths=[265, 265]))

    return build_pdf_buffer(story)
