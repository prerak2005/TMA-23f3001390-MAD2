from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from app import db
from app.decorators import role_required
from app.models import Booking, Trek

staff_bp = Blueprint("staff", __name__, url_prefix="/api/staff")

STAFF_ALLOWED_STATUS = {"Open", "Closed", "Ongoing", "Completed"}


def current_staff_id():
    return int(get_jwt_identity())


def get_assigned_trek_or_error(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return None, (jsonify({"error": "trek not found"}), 404)
    if trek.assigned_staff_id != current_staff_id():
        return None, (jsonify({"error": "forbidden"}), 403)
    return trek, None


def trek_summary(trek):
    registered_count = Booking.query.filter_by(trek_id=trek.id, status="Booked").count()
    return {
        "id": trek.id,
        "name": trek.name,
        "location": trek.location,
        "difficulty": trek.difficulty,
        "duration_days": trek.duration_days,
        "available_slots": trek.available_slots,
        "status": trek.status,
        "start_date": trek.start_date.isoformat() if trek.start_date else None,
        "end_date": trek.end_date.isoformat() if trek.end_date else None,
        "registered_count": registered_count,
    }


@staff_bp.get("/ping")
@role_required("staff")
def staff_ping():
    return jsonify({"ok": True, "role": "staff"}), 200


@staff_bp.get("/dashboard")
@role_required("staff")
def staff_dashboard():
    staff_id = current_staff_id()
    treks = (
        Trek.query.filter_by(assigned_staff_id=staff_id)
        .order_by(Trek.id.desc())
        .all()
    )
    return jsonify({
        "treks": [trek_summary(t) for t in treks],
        "total_assigned": len(treks),
    }), 200


@staff_bp.get("/treks/<int:trek_id>")
@role_required("staff")
def get_staff_trek(trek_id):
    trek, err = get_assigned_trek_or_error(trek_id)
    if err:
        return err
    return jsonify(trek_summary(trek)), 200


@staff_bp.patch("/treks/<int:trek_id>")
@role_required("staff")
def update_staff_trek(trek_id):
    trek, err = get_assigned_trek_or_error(trek_id)
    if err:
        return err

    data = request.get_json(silent=True) or {}
    if "available_slots" not in data and "status" not in data:
        return jsonify({"error": "available_slots or status is required"}), 400

    if "available_slots" in data:
        try:
            slots = int(data.get("available_slots"))
        except (TypeError, ValueError):
            return jsonify({"error": "available_slots must be an integer"}), 400
        if slots < 0:
            return jsonify({"error": "available_slots cannot be negative"}), 400
        trek.available_slots = slots

    if "status" in data:
        status = data.get("status")
        if status not in STAFF_ALLOWED_STATUS:
            return jsonify({
                "error": "status must be Open, Closed, Ongoing, or Completed"
            }), 400
        trek.status = status

    db.session.commit()
    return jsonify(trek_summary(trek)), 200
