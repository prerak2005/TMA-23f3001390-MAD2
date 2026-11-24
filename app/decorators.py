from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

from app.models import User


def role_required(*roles):
    """Require a valid JWT and one of the given roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            role = claims.get("role")
            if role not in roles:
                return jsonify({"error": "forbidden"}), 403

            user_id = get_jwt_identity()
            user = User.query.get(int(user_id))
            if not user or not user.is_active or user.is_blacklisted:
                return jsonify({"error": "account is inactive or blacklisted"}), 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator
