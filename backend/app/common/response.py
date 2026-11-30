from flask import jsonify
from bson import ObjectId
from bson.decimal128 import Decimal128
from datetime import datetime, date, timezone

def serialize_mongo(obj):
    """Recursively serialize MongoDB objects (ObjectId, Decimal128, datetime) for JSON response."""
    if isinstance(obj, list):
        return [serialize_mongo(item) for item in obj]
    elif isinstance(obj, dict):
        res = {}
        for k, v in obj.items():
            if k == "_id":
                res["id"] = str(v)
            else:
                res[k] = serialize_mongo(v)
        return res
    elif isinstance(obj, ObjectId):
        return str(obj)
    elif isinstance(obj, Decimal128):
        return float(str(obj))
    elif isinstance(obj, datetime):
        # Stored datetimes are UTC; MongoDB hands them back naive. Emit an explicit offset so
        # browsers don't misread them as local time (which shifted every timestamp by +5:30).
        if obj.tzinfo is None:
            obj = obj.replace(tzinfo=timezone.utc)
        return obj.isoformat()
    elif isinstance(obj, date):
        return obj.isoformat()
    return obj

def success_response(data=None, message="Success", status_code=200):
    return jsonify({
        "success": True,
        "data": serialize_mongo(data),
        "message": message
    }), status_code

def error_response(message="An error occurred", status_code=400, errors=None):
    payload = {
        "success": False,
        "error": message
    }
    if errors:
        payload["errors"] = errors
    return jsonify(payload), status_code
