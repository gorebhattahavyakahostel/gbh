from datetime import datetime, timezone
from app.extensions import mongo

def log_audit_event(
    actor: str,
    actor_role: str,
    action: str,
    target_type: str,
    target_id: str,
    previous_values: dict = None,
    new_values: dict = None,
    remarks: str = "",
    ip_address: str = ""
):
    """
    Record an immutable audit log entry.
    Secrets, passwords, and OTPs must never be included in previous_values or new_values.
    """
    try:
        entry = {
            "actor": actor,
            "actor_role": actor_role,
            "action": action,
            "target_type": target_type,
            "target_id": str(target_id),
            "previous_values": previous_values or {},
            "new_values": new_values or {},
            "remarks": remarks,
            "ip_address": ip_address,
            "timestamp": datetime.now(timezone.utc)
        }
        mongo.db.audit_logs.insert_one(entry)
    except Exception as e:
        print(f"[AUDIT LOG ERROR] Failed to record audit log: {e}")
