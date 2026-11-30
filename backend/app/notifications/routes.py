from flask import Blueprint, g
from bson import ObjectId
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required

notifications_bp = Blueprint("notifications", __name__)

def visible_notifications_query(user):
    """
    Notifications addressed to this user, plus role-wide broadcasts (stored without a
    recipient email). Matching on role alone used to expose every student's personal
    notifications to every other student.
    """
    return {
        "$or": [
            {"recipient_email": user["email"]},
            {"recipient_email": None, "recipient_role": user["role"]}
        ]
    }

@notifications_bp.route("", methods=["GET"])
@jwt_required
def get_user_notifications():
    """Retrieve notifications for the authenticated user."""
    user = g.current_user
    notifications = list(mongo.db.notifications.find(
        visible_notifications_query(user)
    ).sort("created_at", -1).limit(30))
    return success_response(notifications)

@notifications_bp.route("/<notification_id>/read", methods=["POST"])
@jwt_required
def mark_as_read(notification_id):
    """Mark one of the caller's own notifications as read."""
    try:
        obj_id = ObjectId(notification_id)
    except Exception:
        return error_response("Invalid notification ID.", 400)

    query = visible_notifications_query(g.current_user)
    query["_id"] = obj_id
    result = mongo.db.notifications.update_one(query, {"$set": {"is_read": True}})
    if result.matched_count == 0:
        return error_response("Notification not found.", 404)
    return success_response(None, "Notification marked as read.")
