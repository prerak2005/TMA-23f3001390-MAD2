from flask import Blueprint, jsonify
from sqlalchemy import func

from app.decorators import role_required
from app.models import Booking, Trek, User

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/ping")
@role_required("admin")
def admin_ping():
    return jsonify({"ok": True, "role": "admin"}), 200


@admin_bp.get("/stats")
@role_required("admin")
def admin_stats():
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role="trekker").count()
    total_staff = User.query.filter_by(role="staff").count()
    total_bookings = Booking.query.count()

    status_rows = (
        Trek.query.with_entities(Trek.status, func.count(Trek.id))
        .group_by(Trek.status)
        .all()
    )
    treks_by_status = {status: count for status, count in status_rows}

    return jsonify({
        "total_treks": total_treks,
        "total_users": total_users,
        "total_staff": total_staff,
        "total_bookings": total_bookings,
        "treks_by_status": treks_by_status,
    }), 200
