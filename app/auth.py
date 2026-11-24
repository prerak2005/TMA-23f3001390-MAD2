from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

from app import db
from app.decorators import role_required
from app.models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or not password:
        return jsonify({"error": "name, email, and password are required"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email already registered"}), 409

    user = User(name=name, email=email, role="trekker")
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return jsonify({
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
    }), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "email and password are required"}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "invalid email or password"}), 401

    if user.is_blacklisted or not user.is_active:
        return jsonify({"error": "account is inactive or blacklisted"}), 403

    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role},
    )
    return jsonify({
        "access_token": token,
        "role": user.role,
        "name": user.name,
        "email": user.email,
    }), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = get_jwt_identity()
    user = User.query.get(int(user_id))
    if not user:
        return jsonify({"error": "user not found"}), 404
    if not user.is_active or user.is_blacklisted:
        return jsonify({"error": "account is inactive or blacklisted"}), 403

    return jsonify({
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
    }), 200


# Tiny role-gated stubs so RBAC can be tested before real dashboards
admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")
staff_bp = Blueprint("staff", __name__, url_prefix="/api/staff")
user_bp = Blueprint("user", __name__, url_prefix="/api/user")


@admin_bp.get("/ping")
@role_required("admin")
def admin_ping():
    return jsonify({"ok": True, "role": "admin"}), 200


@staff_bp.get("/ping")
@role_required("staff")
def staff_ping():
    return jsonify({"ok": True, "role": "staff"}), 200


@user_bp.get("/ping")
@role_required("trekker")
def user_ping():
    return jsonify({"ok": True, "role": "trekker"}), 200
