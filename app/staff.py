from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity

from app.decorators import role_required
from app.models import Booking, Trek

staff_bp = Blueprint("staff", __name__, url_prefix="/api/staff")


def current_staff_id():
    return int(get_jwt_identity())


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
