import os
import re
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from flask import Blueprint, request, g, send_file
from werkzeug.utils import secure_filename
from app.extensions import mongo
from app.config import Config
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required, require_active_mess_room, roles_required, get_current_active_room_info
from app.common.timezone import parse_date, is_date_in_period, get_current_billing_period, is_valid_period
from app.common.validators import validate_file_signature
from app.common.decimal_util import to_decimal128, to_decimal, format_inr
from app.common.settings import get_report_window_days
from app.audit.service import log_audit_event
from app.bills.service import is_period_frozen
from app.rotations.session_service import (
    ensure_active_session_exists,
    get_current_active_session,
    enrich_session,
    process_pending_monthly_rotation,
)

def _frozen_period_error(period):
    """Once a month's bills are sent they are final: its expenses can't change until it is reopened."""
    if period and is_period_frozen(period):
        return error_response(
            f"Bills for {period} have already been sent to students, so its expenses can no longer change. "
            "Ask the Admin to reopen the month first.",
            409
        )
    return None

def _closed_session_or_period_error(expense, user):
    """
    Permanent historical protection (Section 6):
    Once a mess room session is closed, its historical expense records become permanently read-only
    for EVERYONE — including Admin and Mess Representatives.
    """
    active_sess = get_current_active_session()
    exp_session_id = expense.get("session_id")

    if exp_session_id:
        sess_doc = mongo.db.mess_sessions.find_one({"session_id": exp_session_id})
        if sess_doc and sess_doc.get("status") != "active":
            return error_response(
                f"Historical records are permanently read-only: Session '{exp_session_id}' is closed. No one (including Admin) can edit or delete historical expenses.",
                403
            )
        if active_sess and exp_session_id != active_sess.get("session_id"):
            return error_response(
                f"Historical records are permanently read-only: Session '{exp_session_id}' is not the currently active session.",
                403
            )
    else:
        # Legacy records without session_id from a past period or another room are also immutable
        if expense.get("billing_period") != get_current_billing_period():
            return error_response(
                "Historical records are permanently read-only: Expenses from a closed billing period cannot be edited or deleted.",
                403
            )
        if active_sess and int(expense.get("room_number", -1)) != int(active_sess.get("room_number", -2)):
            return error_response(
                "Historical records are permanently read-only: Expenses from a previous room session cannot be edited or deleted.",
                403
            )

    if user["role"] == "mess_representative" and int(expense["room_number"]) != int(user["assigned_room"]):
        return error_response("Unauthorized to modify expenses of another room.", 403)

    frozen = _frozen_period_error(expense.get("billing_period"))
    if frozen:
        return frozen

    return None

def _closed_period_error(expense, user):
    """Backward-compatible wrapper enforcing permanent closed-session immutability."""
    return _closed_session_or_period_error(expense, user)

expenses_bp = Blueprint("expenses", __name__)

CATEGORY_ALIASES = {
    "milk & dairy": "Milk",
    "dairy": "Milk",
    "milk": "Milk",
    "vegetables": "Vegetables and coconut",
    "vegetable": "Vegetables and coconut",
    "vegetables and coconut": "Vegetables and coconut",
    "coconut": "Vegetables and coconut",
    "provisions": "Provisions",
    "provision": "Provisions",
    "fuel & gas": "Gas cylinders",
    "fuel": "Gas cylinders",
    "gas": "Gas cylinders",
    "gas cylinders": "Gas cylinders",
    "cook salary": "Cook salary",
    "additional cook salary": "Additional cook salary",
    "sweeper salary": "Sweeper salary",
    "electricity": "Electricity",
    "power": "Electricity",
    "paper bill": "Paper bill",
    "cleaning": "Cleaning accessories",
    "cleaning accessories": "Cleaning accessories",
    "waste disposal": "Waste disposal",
    "maintenance": "Other",
    "other": "Other",
}

def normalize_category(cat: str):
    """Normalize common category aliases and casing to canonical configured categories."""
    if not cat:
        return cat
    cat_clean = cat.strip()
    cat_lower = cat_clean.lower()
    
    if cat_lower in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[cat_lower]

    for allowed in get_allowed_categories():
        if allowed.lower() == cat_lower:
            return allowed
            
    return cat_clean

def get_allowed_categories():
    """Retrieve configured expense categories from DB or fallback."""
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("expense_categories"):
        return cfg["expense_categories"]
    from app.seed import DEFAULT_EXPENSE_CATEGORIES
    return DEFAULT_EXPENSE_CATEGORIES

@expenses_bp.route("/categories", methods=["GET"])
@jwt_required
def list_categories():
    """Return available expense categories."""
    return success_response(get_allowed_categories())

@expenses_bp.route("", methods=["POST"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def add_expense():
    """
    Record monthly mess expense with optional verified bill attachment.
    Enforces that expense date must belong to active billing month.
    """
    user = g.current_user

    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("reductions_locked", False):
        if user["role"] != "admin":
            return error_response(
                "Expense entry is currently locked by administration. Mess room representatives cannot record new expenses while portal is locked.",
                403
            )

    process_pending_monthly_rotation()
    active_sess = ensure_active_session_exists()
    active_room = get_current_active_room_info()
    current_period = active_sess["billing_period"] if active_sess else get_current_billing_period()

    data_payload = request.form if request.form else (request.get_json(silent=True) or {})

    # Reject explicit closed/non-active session targeting
    req_session_id = str(data_payload.get("session_id") or "").strip()
    if req_session_id and active_sess and req_session_id != active_sess["session_id"]:
        return error_response(
            f"Rejected: Session '{req_session_id}' is closed. Only the currently active session ({active_sess['session_id']}) accepts new expenses.",
            403
        )

    if user["role"] == "admin":
        raw_room = data_payload.get("room_number") or (active_sess.get("room_number") if active_sess else (active_room.get("room_number") if active_room else None))
        if not raw_room:
            return error_response("Room number required.", 400)
        try:
            room_number = int(raw_room)
        except (TypeError, ValueError):
            return error_response("Invalid room number.", 400)
        if not mongo.db.rooms.find_one({"room_number": room_number}):
            return error_response(f"Room {room_number} does not exist in mess room registry.", 400)
        if active_sess and room_number != int(active_sess["room_number"]):
            return error_response(
                f"Rejected: Only the currently active mess room session (Room {active_sess['room_number']}, Session {active_sess['session_id']}) accepts new expenses.",
                403
            )
    else:
        # A mess representative always records expenses for their own (active) room;
        # a room_number in the request must not let them book costs to another room.
        room_number = int(user.get("assigned_room"))
        if active_sess and room_number != int(active_sess["room_number"]):
            return error_response("Unauthorized: Your room is not the currently active mess room session.", 403)

    expense_date_str = str(data_payload.get("expense_date", "")).strip()
    category = str(data_payload.get("category", "")).strip()
    description = str(data_payload.get("description", "")).strip() or category
    amount_str = str(data_payload.get("amount", "")).strip()

    if not all([expense_date_str, category, amount_str]):
        return error_response("Expense date, category, and amount are required.", 400)

    try:
        exp_date = parse_date(expense_date_str)
    except ValueError:
        return error_response("Invalid expense date format. Expected YYYY-MM-DD.", 400)

    # Server-side validation: Must belong to active billing period & active session
    if user["role"] == "admin":
        expense_period = str(data_payload.get("billing_period") or exp_date.strftime("%Y-%m")).strip()
        if not is_valid_period(expense_period) or not is_date_in_period(exp_date, expense_period):
            return error_response("Expense date must fall inside the given billing period (YYYY-MM).", 400)
        if expense_period != current_period:
            return error_response(
                f"Rejected: Expenses can only be recorded for the active billing month ({current_period}). Closed historical months are read-only.",
                403
            )
    else:
        expense_period = current_period
        if not is_date_in_period(exp_date, current_period):
            return error_response(
                f"Expense date must belong to the active billing month ({current_period}). "
                "Past or future month expense recording is rejected.",
                400
            )
    frozen = _frozen_period_error(expense_period)
    if frozen:
        return frozen

    categories = get_allowed_categories()
    category = normalize_category(category)
    if category not in categories:
        return error_response(f"Invalid category '{category}'. Must be one of configured categories: {', '.join(categories)}", 400)

    try:
        dec_amount = to_decimal(amount_str)
        if dec_amount <= Decimal("0.00"):
            return error_response("Expense amount must be greater than zero.", 400)
    except Exception:
        return error_response("Invalid amount value.", 400)

    # Process attachment if present
    attachment_info = None
    if "bill_file" in request.files:
        file = request.files["bill_file"]
        if file and file.filename:
            orig_filename = secure_filename(file.filename)
            ext = orig_filename.rsplit(".", 1)[-1].lower() if "." in orig_filename else ""
            if ext not in Config.ALLOWED_EXTENSIONS:
                return error_response("Invalid file type. Only PDF, JPG, JPEG, and PNG are accepted.", 400)

            # Security: Verify magic bytes header
            if not validate_file_signature(file.stream, ext):
                return error_response("File verification failed: Content does not match file extension.", 400)

            # File size limit check
            file.seek(0, os.SEEK_END)
            size = file.tell()
            file.seek(0)
            if size > Config.MAX_CONTENT_LENGTH:
                return error_response(f"Attachment exceeds maximum allowed size of {Config.MAX_CONTENT_LENGTH // (1024*1024)}MB.", 400)

            # Store in private upload directory
            os.makedirs(Config.UPLOAD_DIR, exist_ok=True)
            stored_name = f"{uuid.uuid4().hex}.{ext}"
            storage_path = os.path.join(Config.UPLOAD_DIR, stored_name)
            file.save(storage_path)

            attachment_info = {
                "original_filename": orig_filename,
                "stored_filename": stored_name,
                "file_size": size,
                "ext": ext,
                "uploaded_at": datetime.now(timezone.utc)
            }

    now_utc = datetime.now(timezone.utc)
    expense_doc = {
        "session_id": active_sess["session_id"] if active_sess else None,
        "room_number": room_number,
        "billing_period": expense_period,
        "month": exp_date.month,
        "year": exp_date.year,
        "expense_date": expense_date_str,
        "category": category,
        "description": description,
        "amount": to_decimal128(dec_amount),
        "attachment": attachment_info,
        "created_by": user["email"],
        "history": [],
        "created_at": now_utc,
        "updated_at": now_utc
    }
    result = mongo.db.monthly_expenses.insert_one(expense_doc)

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="EXPENSE_CREATED",
        target_type="monthly_expense",
        target_id=str(result.inserted_id),
        new_values={
            "session_id": expense_doc["session_id"],
            "room_number": room_number,
            "period": expense_period,
            "date": expense_date_str,
            "category": category,
            "amount": float(dec_amount),
            "has_attachment": attachment_info is not None
        },
        ip_address=request.remote_addr or ""
    )

    return success_response({
        "expense_id": str(result.inserted_id),
        "session_id": expense_doc["session_id"],
        "formatted_amount": format_inr(dec_amount)
    }, "Expense recorded successfully.", 201)

@expenses_bp.route("", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def list_expenses():
    """
    List expenses with strict session isolation.
    - Mess representative sees ONLY the currently active session's expenses for their room.
    - Admin can query `?session_id=active` (current session only), a specific `?session_id=...`,
      or `?period=...&room_number=...` across historical/all sessions.
    """
    process_pending_monthly_rotation()
    active_sess = ensure_active_session_exists()
    active_period = active_sess["billing_period"] if active_sess else get_current_billing_period()
    period = request.args.get("period") or active_period
    session_filter = request.args.get("session_id", "").strip()
    category = request.args.get("category")
    search = request.args.get("search", "").strip()
    date_filter = request.args.get("date")
    room_filter = request.args.get("room_number")

    query = {}
    user = g.current_user
    if user["role"] == "mess_representative":
        query["session_id"] = active_sess["session_id"]
        query["room_number"] = int(user["assigned_room"])
        period = active_period
    else:
        # Admin
        if session_filter == "active":
            query["session_id"] = active_sess["session_id"]
            period = active_period
        elif session_filter:
            query["session_id"] = session_filter
        else:
            if period and period != "all":
                query["billing_period"] = period
            if room_filter and room_filter != "all":
                try:
                    query["room_number"] = int(room_filter)
                except ValueError:
                    pass

    if category and category != "all":
        query["category"] = category
    if date_filter:
        query["expense_date"] = date_filter
    if search:
        # Literal match: raw user input such as "(" used to be an invalid regex (HTTP 500)
        query["description"] = {"$regex": re.escape(search), "$options": "i"}

    expenses = list(mongo.db.monthly_expenses.find(query).sort("expense_date", -1))

    # Build session status lookup so UI knows which rows belong to closed read-only sessions
    session_ids = {e.get("session_id") for e in expenses if e.get("session_id")}
    closed_session_ids = set()
    if session_ids:
        for s in mongo.db.mess_sessions.find({"session_id": {"$in": list(session_ids)}}, {"session_id": 1, "status": 1}):
            if s.get("status") != "active":
                closed_session_ids.add(s["session_id"])

    # Exact decimal aggregations
    total_amount = Decimal("0.00")
    uploaded_bills_count = 0
    category_totals = {}
    monthly_totals = {}
    room_totals = {}

    for exp in expenses:
        amt = to_decimal(exp.get("amount"))
        total_amount += amt
        cat = exp.get("category", "Other")
        category_totals[cat] = category_totals.get(cat, Decimal("0.00")) + amt

        p = exp.get("billing_period", "Unknown")
        monthly_totals[p] = monthly_totals.get(p, Decimal("0.00")) + amt

        r = f"Room {exp.get('room_number', 'Unknown')}"
        room_totals[r] = room_totals.get(r, Decimal("0.00")) + amt

        if exp.get("attachment"):
            uploaded_bills_count += 1

        exp_sid = exp.get("session_id")
        is_closed = (exp_sid in closed_session_ids) or (
            not exp_sid and (exp.get("billing_period") != active_period or int(exp.get("room_number", -1)) != int(active_sess["room_number"]))
        )
        exp["is_read_only"] = bool(is_closed or is_period_frozen(exp.get("billing_period")))

    serialized_cat_totals = {k: float(v) for k, v in category_totals.items()}
    serialized_monthly_totals = {k: float(v) for k, v in monthly_totals.items()}
    serialized_room_totals = {k: float(v) for k, v in room_totals.items()}

    # Distinct values for Admin filters
    distinct_periods = sorted(list(mongo.db.monthly_expenses.distinct("billing_period")), reverse=True)
    distinct_rooms = sorted(list(mongo.db.monthly_expenses.distinct("room_number")))

    return success_response({
        "expenses": expenses,
        "summary": {
            "billing_period": period,
            "session_id": active_sess["session_id"] if (user["role"] == "mess_representative" or session_filter == "active") else (session_filter or None),
            "total_entries": len(expenses),
            "uploaded_bills_count": uploaded_bills_count,
            "total_amount": float(total_amount),
            "formatted_total_amount": format_inr(total_amount),
            "category_totals": serialized_cat_totals,
            "monthly_totals": serialized_monthly_totals,
            "room_totals": serialized_room_totals,
            "available_periods": distinct_periods,
            "available_rooms": distinct_rooms,
            "active_billing_period": active_period,
            "active_session": enrich_session(active_sess),
            "report_window_days_before_end": get_report_window_days()
        }
    })

@expenses_bp.route("/<expense_id>", methods=["PUT"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def edit_expense(expense_id):
    """
    Edit an existing expense.
    Records previous and new values, user, timestamp, and mandatory reason.
    """
    from bson import ObjectId
    try:
        obj_id = ObjectId(expense_id)
    except Exception:
        return error_response("Invalid expense ID format.", 400)

    user = g.current_user
    expense = mongo.db.monthly_expenses.find_one({"_id": obj_id})
    if not expense:
        return error_response("Expense record not found.", 404)

    # Portal lock check: mess rep cannot edit expenses while locked
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("reductions_locked", False) and user["role"] == "mess_representative":
        return error_response(
            "Portal is currently locked by administration. Mess room representatives cannot edit expenses while locked (Read-Only mode).",
            403
        )

    # Mess rep cannot edit expenses of another room or of an already handed-over month
    blocked = _closed_period_error(expense, user)
    if blocked:
        return blocked

    data = request.get_json() or {}
    reason = data.get("reason", "").strip()
    if not reason:
        return error_response("Mandatory correction reason required for audit tracking.", 400)

    old_values = {
        "description": expense.get("description"),
        "category": expense.get("category"),
        "amount": float(to_decimal(expense.get("amount"))),
        "expense_date": expense.get("expense_date")
    }

    updates = {}
    new_values = {}
    if "description" in data and data["description"]:
        updates["description"] = data["description"].strip()
        new_values["description"] = updates["description"]
    if "category" in data:
        norm_cat = normalize_category(data["category"])
        if norm_cat in get_allowed_categories():
            updates["category"] = norm_cat
            new_values["category"] = updates["category"]
    if "amount" in data:
        try:
            dec = to_decimal(data["amount"])
        except Exception:
            return error_response("Invalid amount value.", 400)
        if not dec.is_finite() or dec <= Decimal("0.00"):
            return error_response("Amount must be greater than zero.", 400)
        updates["amount"] = to_decimal128(dec)
        new_values["amount"] = float(dec)

    now_utc = datetime.now(timezone.utc)
    updates["updated_at"] = now_utc

    history_entry = {
        "action": "EDITED",
        "modified_by": user["email"],
        "role": user["role"],
        "reason": reason,
        "old_values": old_values,
        "new_values": new_values,
        "timestamp": now_utc
    }

    mongo.db.monthly_expenses.update_one(
        {"_id": obj_id},
        {
            "$set": updates,
            "$push": {"history": history_entry}
        }
    )

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="EXPENSE_MODIFIED",
        target_type="monthly_expense",
        target_id=expense_id,
        previous_values=old_values,
        new_values=new_values,
        remarks=reason,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Expense updated and correction logged successfully.")

@expenses_bp.route("/<expense_id>", methods=["DELETE"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def delete_expense(expense_id):
    """Delete an expense record with mandatory reason and audit entry."""
    from bson import ObjectId
    try:
        obj_id = ObjectId(expense_id)
    except Exception:
        return error_response("Invalid expense ID format.", 400)

    user = g.current_user
    expense = mongo.db.monthly_expenses.find_one({"_id": obj_id})
    if not expense:
        return error_response("Expense record not found.", 404)

    # Portal lock check: mess rep cannot delete expenses while locked
    cfg = mongo.db.settings.find_one({"key": "system_config"})
    if cfg and cfg.get("reductions_locked", False) and user["role"] == "mess_representative":
        return error_response(
            "Portal is currently locked by administration. Mess room representatives cannot delete expenses while locked (Read-Only mode).",
            403
        )

    blocked = _closed_period_error(expense, user)
    if blocked:
        return blocked

    data = request.get_json() or {}
    reason = data.get("reason", "").strip()
    if not reason:
        return error_response("Mandatory deletion reason required for audit tracking.", 400)

    # Remove stored attachment if exists
    if expense.get("attachment") and expense["attachment"].get("stored_filename"):
        stored_path = os.path.join(Config.UPLOAD_DIR, expense["attachment"]["stored_filename"])
        if os.path.exists(stored_path):
            try:
                os.remove(stored_path)
            except Exception as e:
                print(f"[ATTACHMENT REMOVE ERROR] {e}")

    mongo.db.monthly_expenses.delete_one({"_id": obj_id})

    log_audit_event(
        actor=user["email"],
        actor_role=user["role"],
        action="EXPENSE_DELETED",
        target_type="monthly_expense",
        target_id=expense_id,
        previous_values={
            "description": expense.get("description"),
            "category": expense.get("category"),
            "amount": float(to_decimal(expense.get("amount")))
        },
        remarks=reason,
        ip_address=request.remote_addr or ""
    )

    return success_response(None, "Expense deleted and action audited successfully.")

@expenses_bp.route("/<expense_id>/attachment", methods=["GET"])
@jwt_required
@require_active_mess_room(allow_admin_override=True)
def download_attachment(expense_id):
    """
    Secure authorized attachment download.
    Strictly verifies user permission; prevents direct public access and path traversal.
    """
    from bson import ObjectId
    try:
        obj_id = ObjectId(expense_id)
    except Exception:
        return error_response("Invalid expense ID format.", 400)

    expense = mongo.db.monthly_expenses.find_one({"_id": obj_id})
    if not expense or not expense.get("attachment"):
        return error_response("Attachment not found.", 404)

    stored_name = expense["attachment"].get("stored_filename")
    # Path traversal protection
    clean_name = secure_filename(stored_name)
    file_path = os.path.abspath(os.path.join(Config.UPLOAD_DIR, clean_name))

    if not file_path.startswith(os.path.abspath(Config.UPLOAD_DIR)):
        return error_response("Access denied: Invalid file path.", 403)
    if not os.path.exists(file_path):
        return error_response("Attachment file not found on disk.", 404)

    orig_name = expense["attachment"].get("original_filename", "bill_attachment")
    return send_file(file_path, download_name=orig_name, as_attachment=False)
