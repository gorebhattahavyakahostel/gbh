from flask import Blueprint, request, g
from bson import ObjectId
from app.extensions import mongo
from app.common.response import success_response, error_response
from app.common.auth_middleware import jwt_required

notifications_bp = Blueprint("notifications", __name__)

@notifications_bp.route("", methods=["GET"])
@jwt_required
def get_user_notifications():
    """Retrieve notifications for the authenticated user."""
    user = g.current_user
    notifications = list(mongo.db.notifications.find({
        "$or": [
            {"recipient_email": user["email"]},
            {"recipient_role": user["role"]}
        ]
    }).sort("created_at", -1).limit(30))
    return success_response(notifications)

@notifications_bp.route("/<notification_id>/read", methods=["POST"])
@jwt_required
def mark_as_read(notification_id):
    """Mark a notification as read."""
    try:
        obj_id = ObjectId(notification_id)
    except Exception:
        return error_response("Invalid notification ID.", 400)

    mongo.db.notifications.update_one(
        {"_id": obj_id},
        {"$set": {"is_read": True}}
    )
    return success_response(None, "Notification marked as read.")
