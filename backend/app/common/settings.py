from app.config import Config
from app.extensions import mongo


def get_system_config() -> dict:
    """Return the admin-editable `system_config` settings document (or an empty dict)."""
    try:
        return mongo.db.settings.find_one({"key": "system_config"}) or {}
    except Exception:
        return {}


def _positive_int(value, default: int) -> int:
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return value if value >= 1 else default


def get_min_reduction_days() -> int:
    """Minimum reduction length: Admin setting first, MIN_REDUCTION_DAYS env value as fallback."""
    return _positive_int(get_system_config().get("min_reduction_days"), Config.MIN_REDUCTION_DAYS)


def get_report_window_days() -> int:
    """Month-end report window length: Admin setting first, env value as fallback."""
    return _positive_int(get_system_config().get("report_window_days_before_end"), Config.REPORT_WINDOW_DAYS_BEFORE_END)
