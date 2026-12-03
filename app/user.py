from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from sqlalchemy import or_

from app import db
from app.decorators import role_required
from app.models import Trek, User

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


def open_trek_to_dict(trek):
    return {
        "id": trek.id,
        "name": trek.name,
        "location": trek.location,
        "difficulty": trek.difficulty,
        "duration_days": trek.duration_days,
        "available_slots": trek.available_slots,
        "description": trek.description,
        "status": trek.status,
        "start_date": trek.start_date.isoformat() if trek.start_date else None,
        "end_date": trek.end_date.isoformat() if trek.end_date else None,
    }


@user_bp.get("/treks")
@role_required("trekker")
def list_open_treks():
    query = Trek.query.filter_by(status="Open")

    difficulty = (request.args.get("difficulty") or "").strip()
    if difficulty:
        query = query.filter(Trek.difficulty == difficulty)

    location = (request.args.get("location") or "").strip()
    if location:
        query = query.filter(Trek.location.ilike(f"%{location}%"))

    duration = (request.args.get("duration_days") or "").strip()
    if duration:
        try:
            duration_days = int(duration)
        except ValueError:
            return jsonify({"error": "duration_days must be an integer"}), 400
        query = query.filter(Trek.duration_days >= duration_days)

    q = (request.args.get("q") or "").strip()
    if q:
        query = query.filter(
            or_(Trek.name.ilike(f"%{q}%"), Trek.location.ilike(f"%{q}%"))
        )

    treks = query.order_by(Trek.id.desc()).all()
    return jsonify([open_trek_to_dict(t) for t in treks]), 200


@user_bp.get("/treks/<int:trek_id>")
@role_required("trekker")
def get_open_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek or trek.status != "Open":
        return jsonify({"error": "trek not found"}), 404
    return jsonify(open_trek_to_dict(trek)), 200
