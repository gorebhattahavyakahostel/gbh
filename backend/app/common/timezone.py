from datetime import datetime, date
import pytz
from app.config import Config

LOCAL_TZ = pytz.timezone(Config.TIMEZONE)

def get_now_utc() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(pytz.utc)

def get_now_local() -> datetime:
    """Return current datetime in Asia/Kolkata timezone."""
    return datetime.now(LOCAL_TZ)

def get_current_billing_period() -> str:
    """
    Return active billing period as 'YYYY-MM'.
    Checks MongoDB billing_periods collection for active period,
    falling back to current Asia/Kolkata calendar month.
    """
    try:
        from app.extensions import mongo
        active_bp = mongo.db.billing_periods.find_one({
            "$or": [
                {"status": "active"},
                {"is_active": True}
            ]
        })
        if active_bp and active_bp.get("period"):
            return active_bp["period"]
    except Exception:
        pass
    now = get_now_local()
    return now.strftime("%Y-%m")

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
