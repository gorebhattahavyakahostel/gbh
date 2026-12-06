import calendar
from datetime import datetime, date, timezone as dt_timezone
import pytz
from app.config import Config

LOCAL_TZ = pytz.timezone(Config.TIMEZONE)

def get_now_utc() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(pytz.utc)

def get_now_local() -> datetime:
    """Return current datetime in Asia/Kolkata timezone."""
    return datetime.now(LOCAL_TZ)

def as_utc(dt):
    """
    Return `dt` as a timezone-aware UTC datetime.
    PyMongo returns naive datetimes (which are always UTC) unless the client is tz_aware,
    so values read from MongoDB must be normalised before comparing with aware datetimes.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=dt_timezone.utc)
    return dt.astimezone(dt_timezone.utc)

def get_current_billing_period() -> str:
    """
    Return active billing period as 'YYYY-MM'.
    Checks MongoDB billing_periods collection first (kept synced with active mess_session),
    then active mess_sessions, falling back to current Asia/Kolkata calendar month.
    """
    try:
        from app.extensions import mongo
        active_bp = mongo.db.billing_periods.find_one(
            {"$or": [{"status": "active"}, {"is_active": True}]},
            {"_id": 0, "period": 1},
            sort=[("period", -1)]
        )
        if active_bp and active_bp.get("period"):
            return active_bp["period"]

        active_sess = mongo.db.mess_sessions.find_one(
            {"status": "active"},
            {"_id": 0, "billing_period": 1},
            sort=[("started_at", -1)]
        )
        if active_sess and active_sess.get("billing_period"):
            return active_sess["billing_period"]
    except Exception:
        pass
    return get_now_local().strftime("%Y-%m")

def is_valid_period(period_str) -> bool:
    """Check that a value is a 'YYYY-MM' billing period string."""
    try:
        datetime.strptime(period_str, "%Y-%m")
        return True
    except (TypeError, ValueError):
        return False

def get_period_bounds(period_str: str):
    """Return (first_day, last_day) date objects for a 'YYYY-MM' billing period."""
    year, month = (int(part) for part in period_str.split("-"))
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)

def parse_date(date_str: str) -> date:
    """Parse 'YYYY-MM-DD' into a date object."""
    return datetime.strptime(date_str, "%Y-%m-%d").date()

def is_date_in_period(d: date, period_str: str) -> bool:
    """Check if a date belongs to the given 'YYYY-MM' period."""
    return d.strftime("%Y-%m") == period_str

def calculate_in_between_days(from_date: date, to_date: date) -> int:
    """
    Calculate in-between days (exclusive of both start and end dates).
    Example: 2026-11-22 to 2026-11-29 = 6 days (not 8).
    Formula: max(0, (to_date - from_date).days - 1)
    """
    if from_date >= to_date:
        return 0
    return max(0, (to_date - from_date).days - 1)

def calculate_inclusive_days(from_date: date, to_date: date) -> int:
    """In-between calendar days: max(0, (to_date - from_date).days - 1)"""
    return calculate_in_between_days(from_date, to_date)
