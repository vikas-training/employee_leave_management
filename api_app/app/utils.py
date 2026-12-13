from functools import wraps
from flask import current_app, jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            role = get_jwt().get("role")
            if role not in roles:
                current_app.logger.warning(
                    "Authorization denied actor_id=%s required_roles=%s",
                    get_jwt_identity(),
                    ",".join(roles),
                )
                return jsonify({"success": False, "message": "You do not have permission to perform this action."}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def error(message, status):
    return jsonify({"success": False, "message": message}), status
