from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from app import db
from app.decorators import role_required
from app.models import User

user_bp = Blueprint("user", __name__, url_prefix="/api/user")


def current_user():
    return User.query.get(int(get_jwt_identity()))


def profile_to_dict(user):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
    }


@user_bp.get("/ping")
@role_required("trekker")
def user_ping():
    return jsonify({"ok": True, "role": "trekker"}), 200


@user_bp.get("/profile")
@role_required("trekker")
def get_profile():
    user = current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404
    return jsonify(profile_to_dict(user)), 200


@user_bp.patch("/profile")
@role_required("trekker")
def update_profile():
    user = current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "name cannot be empty"}), 400
        user.name = name
    if "phone" in data:
        user.phone = (data.get("phone") or "").strip() or None
    if "password" in data:
        password = data.get("password") or ""
        if len(password) < 6:
            return jsonify({"error": "password must be at least 6 characters"}), 400
        user.set_password(password)

    db.session.commit()
    return jsonify(profile_to_dict(user)), 200
