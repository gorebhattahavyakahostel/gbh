import io
from datetime import datetime
from xml.sax.saxutils import escape as _xml_escape
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from app.common.decimal_util import format_inr, to_decimal

def _t(value, limit=None) -> str:
    """
    Escape user-supplied text for ReportLab Paragraph markup. Paragraphs parse an XML-like
    mini-language, so text such as "x<y" in a description used to crash PDF generation.
    """
    text = "" if value is None else str(value)
    if limit is not None:
        text = text[:limit]
    return _xml_escape(text)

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
    story.append(Paragraph(f"{_t(hostel_name)} — Student Roster", styles['GBHSubtitle']))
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
            Paragraph(_t(s.get("student_id", "")), styles['TableCell']),
            Paragraph(_t(s.get("name", "")), styles['TableCellBold']),
            Paragraph(_t(s.get("email", "")), styles['TableCell']),
            Paragraph(_t(s.get("mobile", "")), styles['TableCell']),
            Paragraph(_t(s.get("hostel_room_number", "")), styles['TableCell']),
            Paragraph(format_inr(s.get("monthly_rent")), styles['TableCell']),
            Paragraph(_t(s.get("account_status", "")).upper(), styles['TableCell'])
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
    story.append(Paragraph(f"{_t(hostel_name)} — Mess Reduction Report", styles['GBHSubtitle']))
    story.append(Paragraph(f"Billing Period: {_t(billing_period)} | Generated: {datetime.now().strftime('%d %B %Y')}", styles['TableCell']))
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
            Paragraph(_t(r.get("student_id", "")), styles['TableCell']),
            Paragraph(_t(r.get("student_name", "")), styles['TableCellBold']),
            Paragraph(_t(r.get("from_date", "")), styles['TableCell']),
            Paragraph(_t(r.get("to_date", "")), styles['TableCell']),
            Paragraph(_t(r.get("total_days", 0)), styles['TableCellBold']),
            Paragraph(_t(r.get("status", "")).upper(), status_style),
            Paragraph(_t(r.get("reason", ""), 30), styles['TableCell']),
            Paragraph(_t(r.get("remarks") or "", 25), styles['TableCell'])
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
    story.append(Paragraph(f"{_t(hostel_name)} — Monthly Expense Report", styles['GBHSubtitle']))
    story.append(Paragraph(f"Mess Room: {_t(room_number)} | Billing Month: {_t(billing_period)}", styles['ReportHeader']))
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
            Paragraph(_t(e.get("expense_date", "")), styles['TableCell']),
            Paragraph(_t(e.get("category", "")), styles['TableCellBold']),
            Paragraph(_t(e.get("description", "")), styles['TableCell']),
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
            Paragraph(_t(cat), styles['TableCell']),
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
    story.append(Paragraph(f"<b>{_t(hostel_name)}</b>", styles['GBHTitle']))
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
         Paragraph("<b>Date of Expense:</b>", styles['TableCellBold']), Paragraph(_t(expense.get("expense_date", "")), styles['TableCell'])],
        [Paragraph("<b>Mess Room:</b>", styles['TableCellBold']), Paragraph(f"Room {_t(expense.get('room_number', ''))}", styles['TableCell']),
         Paragraph("<b>Billing Month:</b>", styles['TableCellBold']), Paragraph(_t(expense.get("billing_period", "")), styles['TableCell'])],
        [Paragraph("<b>Category:</b>", styles['TableCellBold']), Paragraph(_t(expense.get("category", "")), styles['TableCellBold']),
         Paragraph("<b>Recorded By:</b>", styles['TableCellBold']), Paragraph(_t(expense.get("created_by", "Mess Representative")), styles['TableCell'])],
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
            Paragraph(f"<b>{_t(expense.get('category', ''))}</b><br/><br/>{_t(expense.get('description', ''))}", styles['TableCell']),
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
