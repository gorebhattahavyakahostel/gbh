import calendar
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pymongo.errors import DuplicateKeyError

from app.extensions import mongo
from app.common.timezone import get_now_local, get_period_bounds
from app.common.decimal_util import to_decimal, to_decimal128, format_inr
from app.audit.service import log_audit_event
from app.notifications.service import create_in_app_notification

ALL_ROOM_NUMBERS = [
    102, 103, 104, 105, 106, 107,
    202, 203, 204, 205, 206, 207,
    301, 302, 303, 304, 305, 306, 307
]

_session_lock = threading.RLock()
_scheduler_started = False
_scheduler_lock = threading.Lock()


def switch_active_room(new_room: int, now_utc: datetime, session=None, extra_room_fields: dict = None):
    """Make `new_room` the single active mess room and its representative the only active mess login."""
    new_room = int(new_room)
    mongo.db.rooms.update_many(
        {"is_current_active": True, "room_number": {"$ne": new_room}},
        {"$set": {
            "is_current_active": False,
            "status": "inactive",
            "deactivation_date": now_utc,
            "updated_at": now_utc
        }},
        session=session
    )
    active_fields = {
        "is_current_active": True,
        "status": "active",
        "activation_date": now_utc,
        "deactivation_date": None,
        "updated_at": now_utc,
    }
    if extra_room_fields:
        active_fields.update(extra_room_fields)
    mongo.db.rooms.update_one(
        {"room_number": new_room},
        {"$set": active_fields},
        session=session
    )
    # Deactivate all other mess representative accounts in users collection, activate new room
    mongo.db.users.update_many(
        {"role": "mess_representative", "assigned_room": {"$ne": new_room}},
        {"$set": {"is_active": False, "updated_at": now_utc}},
        session=session
    )
    mongo.db.users.update_one(
        {"role": "mess_representative", "assigned_room": new_room},
        {"$set": {"is_active": True, "updated_at": now_utc}},
        session=session
    )


def generate_session_id(billing_period: str, room_number: int) -> str:
    """Create a guaranteed-unique session ID for a mess room activation."""
    compact_period = str(billing_period).replace("-", "")
    return f"MS-{compact_period}-{int(room_number)}-{uuid.uuid4().hex[:8].upper()}"


def next_period_str(period_str: str) -> str:
    """Return the 'YYYY-MM' string for the calendar month following `period_str`."""
    dt = datetime.strptime(period_str, "%Y-%m")
    if dt.month == 12:
        return f"{dt.year + 1}-01"
    return f"{dt.year}-{dt.month + 1:02d}"


def get_rotation_config() -> dict:
    """Return configured predefined rotation sequence and automation settings."""
    cfg = mongo.db.settings.find_one({"key": "system_config"}) or {}
    if "rotation_sequence" in cfg and isinstance(cfg["rotation_sequence"], list):
        seq = []
        for r in cfg["rotation_sequence"]:
            try:
                rn = int(r)
                if rn not in seq:
                    seq.append(rn)
            except (TypeError, ValueError):
                pass
    else:
        seq = list(ALL_ROOM_NUMBERS)

    return {
        "rotation_sequence": seq,
        "auto_rotation_enabled": bool(cfg.get("auto_rotation_enabled", True)),
        "rotation_wrap_around": bool(cfg.get("rotation_wrap_around", True)),
        "rotation_alert": cfg.get("rotation_alert"),
    }


def get_next_room_in_sequence(current_room, config: dict = None):
    """
    Compute the next mess room in the configured rotation sequence after `current_room`.
    Returns None if automation is disabled or no next room is configured.
    """
    cfg = config or get_rotation_config()
    if not cfg.get("auto_rotation_enabled", True):
        return None
    seq = cfg.get("rotation_sequence") or []
    if not seq:
        return None

    cur = None
    if current_room is not None:
        try:
            cur = int(current_room)
        except (TypeError, ValueError):
            cur = None

    if cur in seq:
        idx = seq.index(cur)
        if idx + 1 < len(seq):
            return seq[idx + 1]
        return seq[0] if cfg.get("rotation_wrap_around", True) else None

    if cur is not None:
        for rn in seq:
            if rn > cur:
                return rn
    return seq[0] if cfg.get("rotation_wrap_around", True) else None


def get_current_active_session():
    """Return the single active mess session document (or None)."""
    return mongo.db.mess_sessions.find_one({"status": "active"}, sort=[("started_at", -1)])


def active_session_reduction_filter(active_sess: dict) -> dict:
    """
    Reductions the active mess room handles: those submitted during its session, plus
    requests from the same billing month that no other room will ever see again: ones
    submitted before sessions existed (no mess_session_id) and ones still pending from an
    earlier session of the month (e.g. after a mid-month manual assignment).
    """
    period = active_sess["billing_period"]
    return {"$or": [
        {"mess_session_id": active_sess["session_id"]},
        {"billing_period": period, "mess_session_id": {"$in": [None]}},
        {"billing_period": period, "status": "pending"},
    ]}


def _session_expense_stats(session_id: str) -> dict:
    """Compute exact expense entry count and total amount for a session."""
    exps = list(mongo.db.monthly_expenses.find({"session_id": session_id}, {"amount": 1, "attachment": 1}))
    total_amt = sum((to_decimal(e.get("amount")) for e in exps), Decimal("0.00"))
    bills = sum(1 for e in exps if e.get("attachment"))
    return {
        "expense_count": len(exps),
        "total_amount": float(total_amt),
        "formatted_total_amount": format_inr(total_amt),
        "uploaded_bills_count": bills,
    }


def enrich_session(sess_doc: dict, include_expenses: bool = False) -> dict:
    """Serialize a mess_sessions document with live expense stats and submission metadata."""
    if not sess_doc:
        return None
    doc = dict(sess_doc)
    if "_id" in doc:
        doc["id"] = str(doc.pop("_id"))
    stats = _session_expense_stats(doc["session_id"])
    doc.update(stats)
    doc["is_read_only"] = (doc.get("status") == "closed")
    try:
        dt = datetime.strptime(doc["billing_period"], "%Y-%m")
        doc["month_label"] = dt.strftime("%B %Y")
    except Exception:
        doc["month_label"] = doc.get("billing_period", "")
    doc["display_label"] = f"{doc['month_label']} – Room {doc.get('room_number')}"
    if include_expenses:
        exps = list(mongo.db.monthly_expenses.find({"session_id": doc["session_id"]}).sort("expense_date", -1))
        for e in exps:
            e["id"] = str(e.pop("_id"))
            e["amount"] = float(to_decimal(e.get("amount")))
            e["is_read_only"] = doc["is_read_only"]
        doc["expenses"] = exps
    return doc


def activate_mess_session(
    new_room: int,
    billing_period: str,
    assignment_type: str = "manual",
    assigned_by: str = "SYSTEM",
    remarks: str = "",
    now_utc: datetime = None,
    session_callback=None,
):
    """
    Atomically close all currently active mess sessions and open a brand-new unique session
    for `new_room` starting at ₹0. Re-activating the same room ALWAYS creates a new session_id.
    """
    new_room = int(new_room)
    now_utc = now_utc or datetime.now(timezone.utc)
    dt = datetime.strptime(billing_period, "%Y-%m")
    year, month = dt.year, dt.month
    new_session_id = generate_session_id(billing_period, new_room)

    with _session_lock:
        closed_sessions = []
        closing_periods = [
            doc["period"]
            for doc in mongo.db.billing_periods.find(
                {"period": {"$ne": billing_period}, "status": "active"},
                {"period": 1},
            )
            if doc.get("period") and doc["period"] < billing_period
        ]

        def _tx(tx_session):
            nonlocal closed_sessions
            active_list = list(mongo.db.mess_sessions.find({"status": "active"}, session=tx_session))
            closed_sessions = active_list
            if active_list:
                mongo.db.mess_sessions.update_many(
                    {"status": "active"},
                    {"$set": {
                        "status": "closed",
                        "ended_at": now_utc,
                        "closed_by": assigned_by,
                        "updated_at": now_utc
                    }},
                    session=tx_session
                )

            new_sess_doc = {
                "session_id": new_session_id,
                "room_number": new_room,
                "billing_period": billing_period,
                "month": month,
                "year": year,
                "assignment_type": assignment_type,
                "assigned_by": assigned_by,
                "assigned_at": now_utc,
                "started_at": now_utc,
                "ended_at": None,
                "closed_by": None,
                "status": "active",
                "remarks": remarks,
                "created_at": now_utc,
                "updated_at": now_utc,
            }
            mongo.db.mess_sessions.insert_one(new_sess_doc, session=tx_session)

            switch_active_room(
                new_room,
                now_utc,
                session=tx_session,
                extra_room_fields={
                    "active_billing_period": billing_period,
                    "active_session_id": new_session_id,
                },
            )

            # Complete all other billing periods so only `billing_period` remains active
            mongo.db.billing_periods.update_many(
                {"period": {"$ne": billing_period}, "status": "active"},
                {"$set": {
                    "status": "completed",
                    "is_active": False,
                    "completed_at": now_utc,
                    "closed_by": assigned_by,
                    "updated_at": now_utc,
                }},
                session=tx_session
            )
            mongo.db.billing_periods.update_one(
                {"period": billing_period},
                {
                    "$set": {
                        "active_room": new_room,
                        "active_session_id": new_session_id,
                        "status": "active",
                        "is_active": True,
                        "month": month,
                        "year": year,
                        "updated_at": now_utc,
                    },
                    "$setOnInsert": {
                        "started_at": now_utc,
                        "created_at": now_utc,
                    },
                },
                upsert=True,
                session=tx_session
            )

            if assignment_type in ("manual", "automatic"):
                superseded_note = (
                    "Superseded by automatic monthly rotation"
                    if assignment_type == "automatic"
                    else "Superseded by manual room assignment"
                )
                mongo.db.mess_rotations.update_many(
                    {"status": {"$in": ["proposed", "handover_submitted"]}},
                    {"$set": {"status": "superseded", "remarks": superseded_note, "updated_at": now_utc}},
                    session=tx_session
                )
                mongo.db.handover_records.update_many(
                    {"status": "submitted"},
                    {"$set": {
                        "status": "superseded",
                        "reviewed_by": assigned_by,
                        "reviewed_at": now_utc,
                        "admin_remarks": superseded_note
                    }},
                    session=tx_session
                )

            if session_callback:
                session_callback(tx_session, new_sess_doc, closed_sessions)

            mongo.db.settings.update_one(
                {"key": "system_config"},
                {"$unset": {"rotation_alert": ""}},
                session=tx_session
            )

            return new_sess_doc

        created = mongo.run_in_transaction(_tx)

        # Immediately generate the 2 monthly PDFs when an old month record moves to history
        historical_periods = set(closing_periods)
        for cs in closed_sessions:
            cp = cs.get("billing_period")
            if cp and cp < billing_period:
                historical_periods.add(cp)

        if historical_periods:
            try:
                from flask import current_app, has_app_context
                in_testing = has_app_context() and bool(current_app.config.get("TESTING"))
                if not in_testing and not mongo.is_mock:
                    from app.reports.archive_service import generate_monthly_archive_report
                    for old_p in sorted(historical_periods):
                        generate_monthly_archive_report(
                            period=old_p,
                            triggered_by="SYSTEM_HISTORY_ARCHIVE",
                            actor_role="system",
                            regenerate=False,
                        )
            except Exception:
                pass

        return created, closed_sessions


def reconcile_legacy_sessions_and_periods():
    """
    Idempotently reconcile legacy billing_periods and untagged monthly_expenses into
    session-scoped records on startup without altering or deleting any expense data.
    """
    with _session_lock:
        now_utc = datetime.now(timezone.utc)
        cal_period = get_now_local().strftime("%Y-%m")

        # 1. Clean up duplicate active billing_periods if legacy data left >1 marked active
        active_bps = list(mongo.db.billing_periods.find({"$or": [{"status": "active"}, {"is_active": True}]}).sort("period", -1))
        if len(active_bps) > 1:
            keeper = next((bp for bp in active_bps if bp.get("period") == cal_period), active_bps[0])
            for bp in active_bps:
                if bp["_id"] != keeper["_id"]:
                    mongo.db.billing_periods.update_one(
                        {"_id": bp["_id"]},
                        {"$set": {"status": "completed", "is_active": False, "updated_at": now_utc}}
                    )

        # Remove stale future empty test periods only if they have no expenses/reductions and are marked completed
        # (never touch any period that has expenses, snapshots, or is active)

        # 2. If mess_sessions already exists, make sure every untagged expense is linked & active session synced
        if mongo.db.mess_sessions.count_documents({}) > 0:
            ensure_active_session_exists()
            return

        # 3. Initial migration of pre-session database into mess_sessions
        active_room_doc = mongo.db.rooms.find_one({"is_current_active": True})
        active_room_no = int(active_room_doc["room_number"]) if active_room_doc else 206

        # Determine initial active period: if calendar month has an active bp OR expenses for active room, use cal_period,
        # else keep the active_bp period (or cal_period if none).
        active_bp = mongo.db.billing_periods.find_one({"$or": [{"status": "active"}, {"is_active": True}]}, sort=[("period", -1)])
        active_period = active_bp["period"] if active_bp and active_bp.get("period") else cal_period
        # If there are already expenses in cal_period for active_room_no, cal_period is clearly the active period
        if mongo.db.monthly_expenses.find_one({"billing_period": cal_period, "room_number": active_room_no}):
            active_period = cal_period

        # Group all existing monthly_expenses by (billing_period, room_number)
        groups = {}
        for exp in mongo.db.monthly_expenses.find({}, {"_id": 1, "billing_period": 1, "room_number": 1, "created_at": 1}):
            bp = exp.get("billing_period") or active_period
            rn = int(exp.get("room_number") or active_room_no)
            groups.setdefault((bp, rn), []).append(exp)

        frozen_periods = {s.get("period") for s in mongo.db.bill_snapshots.find({}, {"period": 1})}
        active_session_created = False

        for (bp, rn), exp_list in sorted(groups.items()):
            is_current = (bp == active_period and rn == active_room_no)
            dt = datetime.strptime(bp, "%Y-%m")
            _, last_day = calendar.monthrange(dt.year, dt.month)
            created_times = [e.get("created_at") for e in exp_list if e.get("created_at")]
            start_dt = min(created_times) if created_times else datetime(dt.year, dt.month, 1, tzinfo=timezone.utc)
            end_dt = None if is_current else (
                max(created_times) if created_times else datetime(dt.year, dt.month, last_day, 23, 59, 59, tzinfo=timezone.utc)
            )
            sess_id = generate_session_id(bp, rn)
            is_frozen = bp in frozen_periods
            sess_doc = {
                "session_id": sess_id,
                "room_number": rn,
                "billing_period": bp,
                "month": dt.month,
                "year": dt.year,
                "assignment_type": "manual" if is_current and active_room_doc and active_room_doc.get("activation_date") else "automatic",
                "assigned_by": "SYSTEM_MIGRATION",
                "assigned_at": start_dt,
                "started_at": start_dt,
                "ended_at": end_dt,
                "closed_by": None if is_current else "SYSTEM_MIGRATION",
                "status": "active" if is_current else "closed",
                "remarks": "Migrated existing mess session records",
                "created_at": start_dt,
                "updated_at": now_utc,
            }
            mongo.db.mess_sessions.insert_one(sess_doc)
            exp_ids = [e["_id"] for e in exp_list]
            mongo.db.monthly_expenses.update_many(
                {"_id": {"$in": exp_ids}},
                {"$set": {"session_id": sess_id, "month": dt.month, "year": dt.year}}
            )
            if is_current:
                active_session_created = True
                mongo.db.rooms.update_one(
                    {"room_number": active_room_no},
                    {"$set": {"active_session_id": sess_id, "active_billing_period": active_period}}
                )
                mongo.db.billing_periods.update_many(
                    {"period": {"$ne": active_period}, "status": "active"},
                    {"$set": {"status": "completed", "is_active": False}}
                )
                mongo.db.billing_periods.update_one(
                    {"period": active_period},
                    {"$set": {
                        "active_room": active_room_no,
                        "active_session_id": sess_id,
                        "status": "active",
                        "is_active": True,
                        "month": dt.month,
                        "year": dt.year,
                        "updated_at": now_utc,
                    }},
                    upsert=True
                )

        if not active_session_created:
            activate_mess_session(
                active_room_no,
                active_period,
                assignment_type="automatic",
                assigned_by="SYSTEM_INITIAL",
                remarks=f"Active session initialized for {active_period} (Room {active_room_no})",
                now_utc=now_utc,
            )


def ensure_active_session_exists():
    """Ensure exactly one active mess session exists matching the currently active room."""
    with _session_lock:
        active_sess = get_current_active_session()
        if active_sess:
            return active_sess
        active_room = mongo.db.rooms.find_one({"is_current_active": True})
        room_no = int(active_room["room_number"]) if active_room else 206
        active_bp = mongo.db.billing_periods.find_one({"$or": [{"status": "active"}, {"is_active": True}]}, sort=[("period", -1)])
        period = active_bp["period"] if active_bp and active_bp.get("period") else get_now_local().strftime("%Y-%m")
        sess, _ = activate_mess_session(
            room_no,
            period,
            assignment_type="automatic",
            assigned_by="SYSTEM_RECOVERY",
            remarks=f"Recovered active session for {period}",
        )
        return sess


def process_pending_monthly_rotation(reference_period: str = None, allow_retry_failed: bool = False) -> dict:
    """
    Calendar-driven automatic monthly mess room rotation (Asia/Kolkata).
    Only rolls forward when target calendar month > current active DB billing period.
    Guarantees at-most-once execution per calendar month using atomic locks.
    """
    with _session_lock:
        cal_period = reference_period or get_now_local().strftime("%Y-%m")
        active_sess = get_current_active_session()
        if not active_sess:
            active_sess = ensure_active_session_exists()

        # Respect explicit active billing_period if set ahead (e.g. test inserting 2027-02 active)
        active_bp = mongo.db.billing_periods.find_one(
            {"$or": [{"status": "active"}, {"is_active": True}]},
            sort=[("period", -1)]
        )
        db_period = (active_bp.get("period") if active_bp else None) or active_sess.get("billing_period") or cal_period

        if db_period >= cal_period:
            return {"rotated": False, "reason": "up_to_date", "active_period": db_period}

        cfg = get_rotation_config()
        if not cfg.get("auto_rotation_enabled", True):
            return {"rotated": False, "reason": "auto_rotation_disabled", "active_period": db_period}

        current_room = active_sess.get("room_number")
        p = db_period
        activated = []
        steps = 0

        while p < cal_period and steps < 24:
            steps += 1
            target_period = next_period_str(p)
            lock_id = f"auto_month:{target_period}"
            now_utc = datetime.now(timezone.utc)

            acquired = False
            try:
                mongo.db.monthly_rotation_locks.insert_one({
                    "_id": lock_id,
                    "period": target_period,
                    "status": "processing",
                    "started_at": now_utc,
                })
                acquired = True
            except DuplicateKeyError:
                existing_lock = mongo.db.monthly_rotation_locks.find_one({"_id": lock_id})
                if existing_lock and existing_lock.get("status") == "completed":
                    p = target_period
                    continue
                # A lock still "processing" long after it started was left by a crash/restart
                # mid-rotation; without this the month could never rotate again.
                started = existing_lock.get("started_at") if existing_lock else None
                if started is not None and started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                stale = (existing_lock and existing_lock.get("status") == "processing"
                         and started is not None and (now_utc - started).total_seconds() > 600)
                if existing_lock and (stale or (existing_lock.get("status") in ("failed", "no_next_room") and allow_retry_failed)):
                    mongo.db.monthly_rotation_locks.update_one(
                        {"_id": lock_id},
                        {"$set": {"status": "processing", "started_at": now_utc, "retried_at": now_utc}}
                    )
                    acquired = True
                else:
                    return {
                        "rotated": bool(activated),
                        "reason": existing_lock.get("status", "already_locked") if existing_lock else "locked",
                        "period": target_period,
                        "activated_sessions": activated,
                    }

            if not acquired:
                break

            next_room = get_next_room_in_sequence(current_room, cfg)
            if next_room is None:
                alert_msg = f"Automatic monthly rotation for {target_period} could not run because no next mess room is configured in the rotation sequence."
                mongo.db.monthly_rotation_locks.update_one(
                    {"_id": lock_id},
                    {"$set": {"status": "no_next_room", "message": alert_msg, "updated_at": now_utc}}
                )
                mongo.db.settings.update_one(
                    {"key": "system_config"},
                    {"$set": {
                        "rotation_alert": {
                            "period": target_period,
                            "message": alert_msg,
                            "created_at": now_utc.isoformat(),
                        }
                    }},
                    upsert=True
                )
                log_audit_event(
                    actor="SYSTEM_AUTO_ROTATION",
                    actor_role="system",
                    action="AUTOMATIC_ROTATION_NO_NEXT_ROOM",
                    target_type="billing_period",
                    target_id=target_period,
                    remarks=alert_msg,
                    ip_address="127.0.0.1"
                )
                create_in_app_notification(
                    None,
                    "admin",
                    "Action Required: Configure Next Mess Room",
                    alert_msg,
                    "rotation"
                )
                return {
                    "rotated": bool(activated),
                    "reason": "no_next_room",
                    "period": target_period,
                    "message": alert_msg,
                    "activated_sessions": activated,
                }

            try:
                new_sess, closed = activate_mess_session(
                    next_room,
                    target_period,
                    assignment_type="automatic",
                    assigned_by="SYSTEM_AUTO_ROTATION",
                    remarks=f"Automatic monthly calendar rotation for {target_period}",
                    now_utc=now_utc,
                )
                mongo.db.monthly_rotation_locks.update_one(
                    {"_id": lock_id},
                    {"$set": {
                        "status": "completed",
                        "room_number": next_room,
                        "session_id": new_sess["session_id"],
                        "completed_at": datetime.now(timezone.utc),
                    }}
                )
                log_audit_event(
                    actor="SYSTEM_AUTO_ROTATION",
                    actor_role="system",
                    action="AUTOMATIC_MONTHLY_ROTATION_ACTIVATED",
                    target_type="mess_session",
                    target_id=new_sess["session_id"],
                    previous_values={"room_number": current_room, "period": p},
                    new_values={"room_number": next_room, "period": target_period, "session_id": new_sess["session_id"]},
                    remarks=f"Calendar month rolled over to {target_period}; Room {next_room} automatically activated.",
                    ip_address="127.0.0.1"
                )
                create_in_app_notification(
                    None,
                    "admin",
                    f"Automatic Monthly Rotation ({target_period})",
                    f"Room {next_room} has been automatically activated for {target_period} (Session {new_sess['session_id']}). Previous Room {current_room} session closed and archived.",
                    "rotation"
                )
                activated.append(new_sess["session_id"])
                current_room = next_room
                p = target_period
            except Exception as exc:
                mongo.db.monthly_rotation_locks.update_one(
                    {"_id": lock_id},
                    {"$set": {"status": "failed", "error": str(exc), "failed_at": datetime.now(timezone.utc)}}
                )
                log_audit_event(
                    actor="SYSTEM_AUTO_ROTATION",
                    actor_role="system",
                    action="AUTOMATIC_MONTHLY_ROTATION_FAILED",
                    target_type="billing_period",
                    target_id=target_period,
                    remarks=str(exc),
                    ip_address="127.0.0.1"
                )
                return {"rotated": bool(activated), "reason": "failed", "error": str(exc), "activated_sessions": activated}

        return {"rotated": bool(activated), "activated_sessions": activated, "active_period": p}


def build_rotation_calendar(active_session: dict, config: dict = None) -> list:
    """
    Build visual 3-step schedule cards: Previous Completed, Current Active, Next Upcoming.
    Matches Section 1 example layout.
    """
    cfg = config or get_rotation_config()
    cards = []

    recent_closed = list(mongo.db.mess_sessions.find({"status": "closed"}).sort("started_at", -1).limit(1))
    if recent_closed:
        c = recent_closed[0]
        dt = datetime.strptime(c["billing_period"], "%Y-%m")
        cards.append({
            "stage": "completed",
            "period": c["billing_period"],
            "month_label": dt.strftime("%B %Y"),
            "room_number": c["room_number"],
            "session_id": c["session_id"],
            "subtitle": f"{dt.strftime('%B')} session · Historical expenses",
            "assignment_type": c.get("assignment_type", "automatic"),
        })

    if active_session:
        dt = datetime.strptime(active_session["billing_period"], "%Y-%m")
        cards.append({
            "stage": "active",
            "period": active_session["billing_period"],
            "month_label": dt.strftime("%B %Y"),
            "room_number": active_session["room_number"],
            "session_id": active_session["session_id"],
            "subtitle": f"{dt.strftime('%B')} session · New expenses",
            "assignment_type": active_session.get("assignment_type", "automatic"),
        })
        nxt_period = next_period_str(active_session["billing_period"])
        nxt_room = get_next_room_in_sequence(active_session["room_number"], cfg)
        ndt = datetime.strptime(nxt_period, "%Y-%m")
        cards.append({
            "stage": "upcoming",
            "period": nxt_period,
            "month_label": ndt.strftime("%B %Y"),
            "room_number": nxt_room,
            "session_id": None,
            "subtitle": "Next room in the rotation sequence" if nxt_room else "No next room configured (Action required)",
            "assignment_type": "automatic",
        })

    return cards


def start_rotation_scheduler(app):
    """Start a background daemon thread checking for Asia/Kolkata month transitions every 60s."""
    global _scheduler_started
    if app.config.get("TESTING") or app.config.get("USE_MOCK_DB"):
        return

    with _scheduler_lock:
        if _scheduler_started:
            return
        _scheduler_started = True

        def _loop():
            import time
            time.sleep(10)
            while True:
                try:
                    with app.app_context():
                        process_pending_monthly_rotation()
                        try:
                            from app.reports.archive_service import run_scheduler_tick
                            run_scheduler_tick(triggered_by="SYSTEM_SCHEDULER")
                        except Exception as arc_exc:
                            app.logger.warning(f"Monthly archive scheduler tick failed: {arc_exc}")
                except Exception as exc:
                    app.logger.warning(f"Monthly rotation scheduler check failed: {exc}")
                time.sleep(60)

        t = threading.Thread(target=_loop, name="gbh-monthly-rotation-scheduler", daemon=True)
        t.start()
