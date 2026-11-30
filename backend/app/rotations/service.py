from app.extensions import mongo
from app.common.timezone import get_current_billing_period

OPEN_ROTATION_STATUSES = ("proposed", "handover_submitted")


def current_cycle_query(active_room):
    """
    Mongo filter for the rotation records of the active room's CURRENT stint as mess room,
    i.e. those created since it was last activated. Earlier cycles (approved, rejected,
    superseded) are history and must not drive the propose -> handover -> approval workflow.
    """
    if not active_room:
        return None
    query = {"previous_active_room": int(active_room["room_number"])}
    activated_at = active_room.get("activation_date")
    if activated_at:
        query["created_at"] = {"$gte": activated_at}
    else:
        query["previous_billing_period"] = get_current_billing_period()
    return query


def latest_cycle_rotation(active_room):
    """Most recent rotation record of the active room's current cycle (or None)."""
    query = current_cycle_query(active_room)
    if query is None:
        return None
    return mongo.db.mess_rotations.find_one(query, sort=[("created_at", -1)])
