import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from xml.sax.saxutils import escape as _xml_escape
from app.common.decimal_util import format_inr, to_decimal

def _t(value, limit=None) -> str:
    """
    Escape user-supplied text for ReportLab Paragraph markup. Paragraphs parse an XML-like
    mini-language, so text such as "x<y" in a description crashed PDF generation (HTTP 500).
    """
    text = "" if value is None else str(value)
    if limit is not None:
        text = text[:limit]
    return _xml_escape(text)

def _room_label(room) -> str:
    """'Room 206' for a room number; other labels (e.g. 'All Rooms' for Admin exports) unchanged."""
    return f"Room {room}" if str(room).isdigit() else str(room)

DEFAULT_HOSTEL_NAME = "Gore Bhatta Havyaka Hostel (GBH)"
ROYAL_BLUE = colors.HexColor('#1e40af')
LIGHT_BLUE = colors.HexColor('#eff6ff')
BORDER_COLOR = colors.HexColor('#cbd5e1')
LIGHT_BORDER = colors.HexColor('#e2e8f0')
DARK_SLATE = colors.HexColor('#0f172a')
MUTED_SLATE = colors.HexColor('#475569')
LIGHT_BG = colors.HexColor('#f8fafc')

def get_base_styles():
    styles = getSampleStyleSheet()
    
    # Header Banner Styles
    styles.add(ParagraphStyle(
        name='BannerTitle',
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=20,
        textColor=colors.white,
        alignment=0
    ))
    styles.add(ParagraphStyle(
        name='BannerSubtitle',
        fontName='Helvetica',
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor('#dbeafe'),
        alignment=0
    ))
    styles.add(ParagraphStyle(
        name='BannerBadge',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=ROYAL_BLUE,
        alignment=1
    ))
    
    # Section Header Styles
    styles.add(ParagraphStyle(
        name='SectionHeader',
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=ROYAL_BLUE
    ))
    
    # Table & Cell Styles
    styles.add(ParagraphStyle(
        name='TableHeader',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
        alignment=0
    ))
    styles.add(ParagraphStyle(
        name='TableHeaderCenter',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
        alignment=1
    ))
    styles.add(ParagraphStyle(
        name='TableCell',
        fontName='Helvetica',
        fontSize=8,
        leading=10.5,
        textColor=DARK_SLATE
    ))
    styles.add(ParagraphStyle(
        name='TableCellCenter',
        fontName='Helvetica',
        fontSize=8,
        leading=10.5,
        textColor=DARK_SLATE,
        alignment=1
    ))
    styles.add(ParagraphStyle(
        name='TableCellBold',
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10.5,
        textColor=DARK_SLATE
    ))
    styles.add(ParagraphStyle(
        name='CardLabel',
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=9.5,
        textColor=MUTED_SLATE
    ))
    styles.add(ParagraphStyle(
        name='CardValue',
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=DARK_SLATE
    ))
    styles.add(ParagraphStyle(
        name='CardValueBold',
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11.5,
        textColor=DARK_SLATE
    ))
    styles.add(ParagraphStyle(
        name='PayableHighlight',
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=20,
        textColor=colors.HexColor('#15803d'),
        alignment=1
    ))
    styles.add(ParagraphStyle(
        name='FooterText',
        fontName='Helvetica',
        fontSize=7.5,
        leading=9.5,
        textColor=MUTED_SLATE,
        alignment=1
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

def create_top_banner(title_text, subtitle_text, styles):
    """Creates a high-impact royal blue header banner as in modern executive case studies."""
    banner_data = [
        [
            Paragraph(f"<b>{title_text}</b>", styles['BannerTitle']),
            Paragraph(f"<font color='#93c5fd'><b>GBH</b></font>", styles['BannerTitle'])
        ],
        [
            Paragraph(subtitle_text, styles['BannerSubtitle']),
            Paragraph(datetime.now().strftime("%d/%m/%Y"), styles['BannerSubtitle'])
        ]
    ]
    t = Table(banner_data, colWidths=[430, 93])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), ROYAL_BLUE),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 14),
        ('RIGHTPADDING', (0, 0), (-1, -1), 14),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
    ]))
    return t

def generate_student_monthly_bill_pdf(student_data: dict, period: str, summary: dict, payment_rules: dict = None, hostel_name: str = DEFAULT_HOSTEL_NAME) -> io.BytesIO:
    """Generate official personalized monthly mess and room rent statement PDF for an individual student."""
    styles = get_base_styles()
    story = []
    rules = payment_rules or {}

    # 1. Top Royal Blue Header Banner
    banner = create_top_banner(
        _t(hostel_name.upper()),
        f"OFFICIAL RESIDENT MONTHLY STATEMENT &bull; BILLING MONTH: {_t(period)}",
        styles
    )
    story.append(banner)
    story.append(Spacer(1, 12))

    # 2. Key Facts & Total Payable Highlight Card
    student_name = student_data.get("name", "Student")
    student_id = student_data.get("student_id", "")
    room_no = student_data.get("hostel_room_number", "")
    due_date = rules.get("due_date_formatted", "10th of next month")
    total_payable = student_data.get("total_payable", 0.0)
    mess_bill = student_data.get("mess_bill", 0.0)
    room_rent = student_data.get("room_rent", 0.0)

    facts_payable_data = [
        [
            # Left Sub-card: Resident Particulars
            Table([
                [Paragraph("<b>Resident Student:</b>", styles['CardLabel']), Paragraph(f"<b>{_t(student_name)}</b>", styles['CardValueBold'])],
                [Paragraph("<b>Student ID:</b>", styles['CardLabel']), Paragraph(str(student_id), styles['CardValue'])],
                [Paragraph("<b>Hostel Room:</b>", styles['CardLabel']), Paragraph(f"Room {room_no}", styles['CardValueBold'])],
                [Paragraph("<b>Billing Period:</b>", styles['CardLabel']), Paragraph(_t(period), styles['CardValue'])],
                [Paragraph("<b>Payment Due Date:</b>", styles['CardLabel']), Paragraph(f"<font color='#b91c1c'><b>{due_date}</b></font>", styles['CardValueBold'])],
            ], colWidths=[95, 175]),
            
            # Right Sub-card: Total Amount Payable Highlight Box
            Table([
                [Paragraph("<b>TOTAL AMOUNT PAYABLE</b>", styles['CardLabel'])],
                [Paragraph(f"<b>₹ {total_payable:,.2f}</b>", styles['PayableHighlight'])],
                [Paragraph(f"Mess Bill: <b>₹ {mess_bill:,.2f}</b>  &bull;  Room Rent: <b>₹ {room_rent:,.2f}</b>", styles['CardLabel'])],
                [Paragraph("Official Institutional Monthly Dues", styles['CardLabel'])]
            ], colWidths=[230])
        ]
    ]

    t_hero = Table(facts_payable_data, colWidths=[280, 243])
    t_hero.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, 0), LIGHT_BG),
        ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#f0fdf4')), # Soft Green / Mint
        ('BOX', (0, 0), (0, 0), 0.75, BORDER_COLOR),
        ('BOX', (1, 0), (1, 0), 1, colors.HexColor('#86efac')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, 0), 'CENTER'),
    ]))
    story.append(t_hero)
    story.append(Spacer(1, 12))

    # 3. Attendance & Meal Allocation Breakdown
    story.append(Paragraph("<b>1. ATTENDANCE & MEAL CALCULATION BASIS</b>", styles['SectionHeader']))
    story.append(Spacer(1, 4))

    days_in_month = student_data.get("days_in_month", 30)
    reduction_days = student_data.get("reduction_days", 0)
    days_present = student_data.get("days_present", 30)
    mpd = summary.get("mpd", student_data.get("mpd", 0.0))

    attend_data = [
        [
            Paragraph("Days in Billing Month", styles['TableHeaderCenter']),
            Paragraph("Approved Reduction Days", styles['TableHeaderCenter']),
            Paragraph("Days Present (Billable)", styles['TableHeaderCenter']),
            Paragraph("Meal Per Day (M.P.D Rate)", styles['TableHeaderCenter'])
        ],
        [
            Paragraph(f"<b>{days_in_month}</b> days", styles['TableCellCenter']),
            Paragraph(f"<b>{reduction_days}</b> days approved", styles['TableCellCenter']),
            Paragraph(f"<font color='#1e40af'><b>{days_present}</b> days</font>", styles['TableCellCenter']),
            Paragraph(f"<b>₹ {mpd:,.2f}</b> / day", styles['TableCellCenter'])
        ]
    ]
    t_attend = Table(attend_data, colWidths=[130, 130, 131, 132])
    t_attend.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BACKGROUND', (0, 1), (-1, 1), LIGHT_BG),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(t_attend)
    story.append(Spacer(1, 12))

    # 4. Itemized Financial Breakdown Table
    story.append(Paragraph("<b>2. ITEMIZED FINANCIAL CHARGES</b>", styles['SectionHeader']))
    story.append(Spacer(1, 4))

    food_cost = student_data.get("food_cost", 0.0)
    common_cost = student_data.get("common_cost", 0.0)

    breakdown_data = [
        [Paragraph("Charge Head / Particulars", styles['TableHeader']), Paragraph("Calculation Breakdown", styles['TableHeader']), Paragraph("Amount (INR)", styles['TableHeaderCenter'])],
        [Paragraph("<b>Food Cost Share</b>", styles['TableCellBold']), Paragraph(f"{days_present} days present &times; ₹{mpd:.2f}/day (M.P.D)", styles['TableCell']), Paragraph(f"₹ {food_cost:,.2f}", styles['TableCellCenter'])],
        [Paragraph("<b>Common Mess Charges</b>", styles['TableCellBold']), Paragraph("Shared equally across all residents for operational overheads", styles['TableCell']), Paragraph(f"₹ {common_cost:,.2f}", styles['TableCellCenter'])],
        [Paragraph("<b>Subtotal (Mess Bill)</b>", styles['TableCellBold']), Paragraph("Food cost share + Common mess charges", styles['TableCell']), Paragraph(f"<b>₹ {mess_bill:,.2f}</b>", styles['TableCellCenter'])],
        [Paragraph("<b>Hostel Room Rent</b>", styles['TableCellBold']), Paragraph(f"Monthly room allocation fee (Room {room_no})", styles['TableCell']), Paragraph(f"₹ {room_rent:,.2f}", styles['TableCellCenter'])],
        [Paragraph("<b>TOTAL PAYABLE AMOUNT</b>", styles['TableHeader']), Paragraph("Mess Bill + Fixed Room Rent", styles['TableHeader']), Paragraph(f"<b>₹ {total_payable:,.2f}</b>", styles['TableHeaderCenter'])],
    ]

    t_breakdown = Table(breakdown_data, colWidths=[175, 228, 120])
    t_breakdown.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BACKGROUND', (0, -1), (-1, -1), DARK_SLATE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(t_breakdown)
    story.append(Spacer(1, 10))

    # 5. Three Key Institutional Payment Guidelines (Numbered Cards 1, 2, 3 as in reference case study)
    story.append(Paragraph("<b>3. PAYMENT GUIDELINES & REGULATIONS</b>", styles['SectionHeader']))
    story.append(Spacer(1, 4))

    guidelines_data = [
        [
            Table([
                [Paragraph("<b>[ 1 ] DUE DATE</b>", styles['CardLabel'])],
                [Paragraph(f"Remit total dues on or before <b>{due_date}</b> directly to the hostel office.", styles['TableCell'])]
            ], colWidths=[165]),
            Table([
                [Paragraph("<b>[ 2 ] LATE FINE RULES</b>", styles['CardLabel'])],
                [Paragraph("₹10/day fine applies from 11th–15th; ₹20/day fine applies after the 15th.", styles['TableCell'])]
            ], colWidths=[165]),
            Table([
                [Paragraph("<b>[ 3 ] VERIFICATION</b>", styles['CardLabel'])],
                [Paragraph("Retain payment confirmation. For bill queries, contact hostel administration.", styles['TableCell'])]
            ], colWidths=[165])
        ]
    ]
    t_guide = Table(guidelines_data, colWidths=[174, 174, 175])
    t_guide.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
        ('BOX', (0, 0), (0, 0), 0.5, BORDER_COLOR),
        ('BOX', (1, 0), (1, 0), 0.5, BORDER_COLOR),
        ('BOX', (2, 0), (2, 0), 0.5, BORDER_COLOR),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    story.append(t_guide)
    story.append(Spacer(1, 22))

    # 6. Official Signatures
    sig_data = [
        [
            Paragraph("____________________________________________<br/><b>Mess Representative / Accountant</b>", styles['TableCellCenter']),
            Paragraph("____________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['TableCellCenter'])
        ]
    ]
    story.append(Table(sig_data, colWidths=[261, 262]))
    story.append(Spacer(1, 10))

    # 7. Light Footer
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=4))
    story.append(Paragraph(
        f"{_t(hostel_name)} &bull; Student Mess & Hostel Management System &bull; System-generated verifiable invoice",
        styles['FooterText']
    ))

    return build_pdf_buffer(story)

def generate_bill_sheet_pdf(bill_data: dict, hostel_name: str = DEFAULT_HOSTEL_NAME) -> io.BytesIO:
    """Generate official institutional monthly mess and rent bill sheet PDF."""
    story = []
    styles = get_base_styles()
    period = bill_data.get("period", "")
    summary = bill_data.get("summary", {})
    rules = bill_data.get("payment_rules", {})

    # 1. Top Banner
    story.append(create_top_banner(
        _t(hostel_name.upper()),
        f"OFFICIAL INSTITUTIONAL MONTHLY MESS & RENT BILL SHEET &bull; PERIOD: {_t(period)}",
        styles
    ))
    story.append(Spacer(1, 10))

    # 2. Executive Summary Card
    summ_table_data = [
        [
            Paragraph(f"<b>Total Food Cost:</b> ₹ {summary.get('total_food_cost', 0):,.2f}", styles['TableCell']),
            Paragraph(f"<b>Total Common Cost:</b> ₹ {summary.get('total_common_cost', 0):,.2f}", styles['TableCell']),
            Paragraph(f"<b>Grand Total Expenses:</b> ₹ {summary.get('grand_total_expenses', 0):,.2f}", styles['TableCellBold']),
        ],
        [
            Paragraph(f"<b>Total Student-Days:</b> {bill_data.get('total_student_days', 0)}", styles['TableCell']),
            Paragraph(f"<b>M.P.D (Food/Day):</b> ₹ {summary.get('mpd', 0):,.2f}", styles['TableCellBold']),
            Paragraph(f"<b>Common Charge/Resident:</b> ₹ {summary.get('common_charge', 0):,.2f}", styles['TableCellBold']),
        ],
        [
            Paragraph(f"<b>Due Date:</b> {rules.get('due_date_formatted', '10th of next month')}", styles['TableCell']),
            Paragraph(f"<b>Payable To:</b> {rules.get('payable_to', 'R S Hegde')}", styles['TableCell']),
            Paragraph("<b>Late Fine:</b> ₹10/day (11th–15th), ₹20/day after 15th", styles['TableCell'])
        ]
    ]
    t_summ = Table(summ_table_data, colWidths=[174, 174, 175])
    t_summ.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_summ)
    story.append(Spacer(1, 10))

    # 3. Student Table Header
    table_data = [
        [
            Paragraph("S.N", styles['TableHeaderCenter']),
            Paragraph("Student Name", styles['TableHeader']),
            Paragraph("Room", styles['TableHeaderCenter']),
            Paragraph("In Mth", styles['TableHeaderCenter']),
            Paragraph("Red", styles['TableHeaderCenter']),
            Paragraph("Pres", styles['TableHeaderCenter']),
            Paragraph("M.P.D", styles['TableHeaderCenter']),
            Paragraph("Common", styles['TableHeaderCenter']),
            Paragraph("Mess Bill", styles['TableHeaderCenter']),
            Paragraph("Rent", styles['TableHeaderCenter']),
            Paragraph("Total", styles['TableHeaderCenter']),
        ]
    ]

    # Student Rows
    students = bill_data.get("students", [])
    for s in students:
        table_data.append([
            Paragraph(str(s.get("sn", "")), styles['TableCellCenter']),
            Paragraph(_t(s.get("name", ""), 20), styles['TableCellBold']),
            Paragraph(str(s.get("hostel_room_number", "")), styles['TableCellCenter']),
            Paragraph(str(s.get("days_in_month", "")), styles['TableCellCenter']),
            Paragraph(str(s.get("reduction_days", "")), styles['TableCellCenter']),
            Paragraph(str(s.get("days_present", "")), styles['TableCellCenter']),
            Paragraph(f"₹{s.get('mpd', 0):.2f}", styles['TableCellCenter']),
            Paragraph(f"₹{s.get('common_cost', 0):.2f}", styles['TableCellCenter']),
            Paragraph(f"<b>₹{s.get('mess_bill', 0):,}</b>", styles['TableCellCenter']),
            Paragraph(f"₹{s.get('room_rent', 0):,.0f}", styles['TableCellCenter']),
            Paragraph(f"<b>₹{s.get('total_payable', 0):,.0f}</b>", styles['TableCellBold']),
        ])

    # Total Row: like the official sheet, it adds the unrounded bills (= the month's expenses).
    # Bills frozen before sheet totals existed fall back to the whole-rupee sums.
    sheet_mess = summary.get('sheet_mess_total', summary.get('sum_mess_bills', 0))
    sheet_grand = summary.get('sheet_grand_total', summary.get('grand_total_payable', 0))
    table_data.append([
        Paragraph("TOTAL", styles['TableHeaderCenter']),
        Paragraph(f"{len(students)} Students", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph(str(bill_data.get("total_student_days", 0)), styles['TableHeaderCenter']),
        Paragraph("", styles['TableHeader']),
        Paragraph("", styles['TableHeader']),
        Paragraph(f"₹{sheet_mess:,.0f}", styles['TableHeaderCenter']),
        Paragraph(f"₹{summary.get('sum_rent_bills', 0):,.0f}", styles['TableHeaderCenter']),
        Paragraph(f"₹{sheet_grand:,.0f}", styles['TableHeaderCenter']),
    ])

    col_widths = [24, 110, 32, 36, 30, 36, 44, 48, 52, 47, 64]
    t_students = Table(table_data, colWidths=col_widths, repeatRows=1)
    t_students.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BACKGROUND', (0, -1), (-1, -1), DARK_SLATE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, LIGHT_BG]),
    ]))
    story.append(t_students)
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "Totals add the unrounded bills, so the mess total equals the month's expenses. "
        f"Each student pays a whole-rupee bill: amount collected ₹{summary.get('sum_mess_bills', 0):,.0f} mess "
        f"+ ₹{summary.get('sum_rent_bills', 0):,.0f} rent = ₹{summary.get('grand_total_payable', 0):,.0f}. "
        "Rent is next month's, paid in advance; students leaving this month pay no rent.",
        styles['TableCell']
    ))
    story.append(Spacer(1, 16))

    # Dual Signature Line
    sig_data = [
        [
            Paragraph("____________________________________________<br/><b>Mess Representative / Accountant</b>", styles['TableCellCenter']),
            Paragraph("____________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['TableCellCenter'])
        ]
    ]
    story.append(Table(sig_data, colWidths=[261, 262]))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER_COLOR, spaceAfter=4))
    story.append(Paragraph(
        f"{_t(hostel_name)} &bull; Institutional Master Bill Sheet &bull; Verified Records",
        styles['FooterText']
    ))

    return build_pdf_buffer(story)

def generate_expenses_pdf(expenses, summary, room_number, billing_period, hostel_name=DEFAULT_HOSTEL_NAME):
    """Generate official monthly expenses and procurement report PDF."""
    styles = get_base_styles()
    story = []

    story.append(create_top_banner(
        _t(hostel_name.upper()),
        f"MONTHLY MESS EXPENSES & PROCUREMENT REPORT &bull; PERIOD: {_t(billing_period)}",
        styles
    ))
    story.append(Spacer(1, 10))

    # Summary box
    summary_data = [
        [
            Paragraph("Active Mess Room", styles['TableHeaderCenter']),
            Paragraph("Total Bill Entries", styles['TableHeaderCenter']),
            Paragraph("Uploaded Invoices", styles['TableHeaderCenter']),
            Paragraph("Grand Total Amount (INR)", styles['TableHeaderCenter'])
        ],
        [
            Paragraph(f"<b>{_t(_room_label(room_number))}</b>", styles['TableCellCenter']),
            Paragraph(str(summary.get("total_entries", 0)), styles['TableCellCenter']),
            Paragraph(str(summary.get("uploaded_bills_count", 0)), styles['TableCellCenter']),
            Paragraph(f"<font color='#15803d'><b>₹ {summary.get('formatted_total_amount', '0.00')}</b></font>", styles['TableCellCenter'])
        ]
    ]
    st = Table(summary_data, colWidths=[120, 120, 130, 153])
    st.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BACKGROUND', (0, 1), (-1, 1), LIGHT_BG),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(st)
    story.append(Spacer(1, 12))

    # Expenses Table
    table_data = [[
        Paragraph("Date", styles['TableHeader']),
        Paragraph("Category", styles['TableHeader']),
        Paragraph("Description", styles['TableHeader']),
        Paragraph("Amount (INR)", styles['TableHeaderCenter']),
        Paragraph("Invoice", styles['TableHeaderCenter'])
    ]]

    for e in expenses:
        table_data.append([
            Paragraph(_t(e.get("expense_date", "")), styles['TableCell']),
            Paragraph(_t(e.get("category", "")), styles['TableCellBold']),
            Paragraph(_t(e.get("description") or "—", 40), styles['TableCell']),
            Paragraph(f"₹ {format_inr(e.get('amount'))}", styles['TableCellCenter']),
            Paragraph("Verified" if e.get("attachment") else "Voucher", styles['TableCellCenter'])
        ])

    et = Table(table_data, colWidths=[70, 110, 203, 80, 60])
    et.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(et)
    story.append(Spacer(1, 12))

    # Category Breakdown
    cat_data = [[Paragraph("Expense Category Breakdown", styles['TableHeader']), Paragraph("Subtotal Amount (INR)", styles['TableHeaderCenter'])]]
    for cat, amt in summary.get("category_totals", {}).items():
        cat_data.append([
            Paragraph(_t(cat), styles['TableCell']),
            Paragraph(f"₹ {format_inr(amt)}", styles['TableCellCenter'])
        ])
    ct = Table(cat_data, colWidths=[363, 160])
    ct.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), DARK_SLATE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(ct)
    story.append(Spacer(1, 15))

    # Footer
    story.append(Paragraph(
        f"{_t(hostel_name)} &bull; Itemized Procurement Audit Trail",
        styles['FooterText']
    ))

    return build_pdf_buffer(story)

def generate_expense_receipt_pdf(expense: dict, hostel_name: str = DEFAULT_HOSTEL_NAME) -> io.BytesIO:
    """Generate individual expense payment receipt PDF voucher."""
    styles = get_base_styles()
    story = []

    story.append(create_top_banner(
        _t(hostel_name.upper()),
        "OFFICIAL EXPENSE PAYMENT VOUCHER & RECEIPT",
        styles
    ))
    story.append(Spacer(1, 12))

    exp_id = str(expense.get("_id", expense.get("id", "")))
    voucher_no = f"GBH-REC-{exp_id[:8].upper()}" if exp_id else "GBH-REC-OFFICIAL"
    amt_formatted = format_inr(expense.get("amount", "0.00"))

    # Meta Table
    meta_data = [
        [Paragraph("<b>Voucher No:</b>", styles['CardLabel']), Paragraph(voucher_no, styles['CardValueBold']),
         Paragraph("<b>Expense Date:</b>", styles['CardLabel']), Paragraph(_t(expense.get("expense_date", "")), styles['CardValue'])],
        [Paragraph("<b>Mess Room:</b>", styles['CardLabel']), Paragraph(f"Room {_t(expense.get('room_number', ''))}", styles['CardValueBold']),
         Paragraph("<b>Billing Month:</b>", styles['CardLabel']), Paragraph(_t(expense.get("billing_period", "")), styles['CardValue'])],
        [Paragraph("<b>Category:</b>", styles['CardLabel']), Paragraph(_t(expense.get("category", "")), styles['CardValueBold']),
         Paragraph("<b>Recorded By:</b>", styles['CardLabel']), Paragraph(_t(expense.get("created_by", "Mess Representative")), styles['CardValue'])],
    ]
    t_meta = Table(meta_data, colWidths=[95, 166, 95, 167])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 12))

    # Detail Table
    detail_data = [
        [Paragraph("Expense Description / Particulars", styles['TableHeader']), Paragraph("Total Amount (INR)", styles['TableHeaderCenter'])],
        [
            Paragraph(f"<b>{_t(expense.get('category', ''))}</b><br/>{_t(expense.get('description', 'Official hostel grocery/procurement expense'))}", styles['TableCell']),
            Paragraph(f"<font size=13 color='#15803d'><b>₹ {amt_formatted}</b></font>", styles['TableCellCenter'])
        ]
    ]
    t_detail = Table(detail_data, colWidths=[373, 150])
    t_detail.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(t_detail)
    story.append(Spacer(1, 24))

    # Dual Signatures
    sig_data = [
        [
            Paragraph("____________________________________________<br/><b>Mess Representative / Payee</b>", styles['TableCellCenter']),
            Paragraph("____________________________________________<br/><b>Hostel Warden / Administrator</b>", styles['TableCellCenter'])
        ]
    ]
    story.append(Table(sig_data, colWidths=[261, 262]))

    return build_pdf_buffer(story)

def generate_reductions_pdf(reductions, billing_period, hostel_name=DEFAULT_HOSTEL_NAME):
    """Generate mess reduction report PDF."""
    styles = get_base_styles()
    story = []

    story.append(create_top_banner(
        _t(hostel_name.upper()),
        f"MESS ATTENDANCE REDUCTION REPORT &bull; PERIOD: {_t(billing_period)}",
        styles
    ))
    story.append(Spacer(1, 10))

    table_data = [[
        Paragraph("Student ID", styles['TableHeader']),
        Paragraph("Name", styles['TableHeader']),
        Paragraph("From Date", styles['TableHeaderCenter']),
        Paragraph("To Date", styles['TableHeaderCenter']),
        Paragraph("Days", styles['TableHeaderCenter']),
        Paragraph("Status", styles['TableHeaderCenter']),
        Paragraph("Reason", styles['TableHeader']),
        Paragraph("Remarks", styles['TableHeader'])
    ]]

    for r in reductions:
        status_color = '#15803d' if r.get('status') == 'approved' else ('#b91c1c' if r.get('status') == 'rejected' else '#b45309')
        status_style = ParagraphStyle(name='Status', parent=styles['TableCellBold'], textColor=colors.HexColor(status_color), alignment=1)
        
        table_data.append([
            Paragraph(_t(r.get("student_id", "")), styles['TableCell']),
            Paragraph(_t(r.get("student_name", "")), styles['TableCellBold']),
            Paragraph(_t(r.get("from_date", "")), styles['TableCellCenter']),
            Paragraph(_t(r.get("to_date", "")), styles['TableCellCenter']),
            Paragraph(str(r.get("total_days", 0)), styles['TableCellCenter']),
            Paragraph(_t(r.get("status", "")).upper(), status_style),
            Paragraph(_t(r.get("reason") or "", 25), styles['TableCell']),
            Paragraph(_t(r.get("remarks") or "", 20), styles['TableCell'])
        ])

    t = Table(table_data, colWidths=[68, 95, 65, 65, 35, 60, 75, 60])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(t)
    return build_pdf_buffer(story)

def generate_student_list_pdf(students, hostel_name=DEFAULT_HOSTEL_NAME):
    """Generate PDF roster of all hostel students."""
    styles = get_base_styles()
    story = []

    story.append(create_top_banner(
        _t(hostel_name.upper()),
        "OFFICIAL STUDENT ROSTER & ROOM ALLOCATIONS",
        styles
    ))
    story.append(Spacer(1, 10))

    table_data = [[
        Paragraph("Student ID", styles['TableHeader']),
        Paragraph("Name", styles['TableHeader']),
        Paragraph("Email", styles['TableHeader']),
        Paragraph("Mobile", styles['TableHeaderCenter']),
        Paragraph("Room", styles['TableHeaderCenter']),
        Paragraph("Rent (INR)", styles['TableHeaderCenter']),
        Paragraph("Status", styles['TableHeaderCenter'])
    ]]

    for s in students:
        table_data.append([
            Paragraph(_t(s.get("student_id", "")), styles['TableCell']),
            Paragraph(_t(s.get("name", "")), styles['TableCellBold']),
            Paragraph(_t(s.get("email", "")), styles['TableCell']),
            Paragraph(_t(s.get("mobile", "")), styles['TableCellCenter']),
            Paragraph(str(s.get("hostel_room_number", "")), styles['TableCellCenter']),
            Paragraph(format_inr(s.get("monthly_rent")), styles['TableCellCenter']),
            Paragraph(_t(s.get("account_status", "")).upper(), styles['TableCellCenter'])
        ])

    t = Table(table_data, colWidths=[80, 100, 120, 73, 40, 60, 50])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ROYAL_BLUE),
        ('BOX', (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, LIGHT_BORDER),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(t)
    return build_pdf_buffer(story)
