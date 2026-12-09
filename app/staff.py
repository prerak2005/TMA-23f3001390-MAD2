from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from sqlalchemy.orm import joinedload

from app import db
from app.cache import cached_json, invalidate_trek_related, try_cached_response, ttl_from_config
from app.decorators import role_required
from app.models import Booking, Trek

staff_bp = Blueprint("staff", __name__, url_prefix="/api/staff")

STAFF_ALLOWED_STATUS = {"Open", "Closed", "Ongoing", "Completed"}
BOOKING_ALLOWED_STATUS = {"Booked", "Cancelled", "Completed"}
SEAT_HOLDING_STATUS = {"Booked", "Completed"}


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
    hit = try_cached_response("staff:dashboard", user_id=staff_id)
    if hit:
        return hit

    treks = (
        Trek.query.filter_by(assigned_staff_id=staff_id)
        .order_by(Trek.id.desc())
        .all()
    )
    payload = {
        "treks": [trek_summary(t) for t in treks],
        "total_assigned": len(treks),
    }
    return cached_json(
        "staff:dashboard",
        payload,
        ttl_from_config("CACHE_TTL_LISTS", 30),
        user_id=staff_id,
    )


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
        # Completing a trek closes remaining Booked participants (no slot restore)
        if status == "Completed":
            Booking.query.filter_by(trek_id=trek.id, status="Booked").update(
                {"status": "Completed"}
            )

    db.session.commit()
    invalidate_trek_related()
    return jsonify(trek_summary(trek)), 200


def participant_to_dict(booking):
    return {
        "booking_id": booking.id,
        "user_id": booking.user_id,
        "user_name": booking.user.name if booking.user else None,
        "user_email": booking.user.email if booking.user else None,
        "booking_date": booking.booking_date.isoformat() if booking.booking_date else None,
        "status": booking.status,
        "payment_status": booking.payment_status,
    }


@staff_bp.get("/treks/<int:trek_id>/participants")
@role_required("staff")
def list_participants(trek_id):
    trek, err = get_assigned_trek_or_error(trek_id)
    if err:
        return err
    bookings = (
        Booking.query.options(joinedload(Booking.user))
        .filter_by(trek_id=trek.id)
        .order_by(Booking.id.desc())
        .all()
    )
    return jsonify([participant_to_dict(b) for b in bookings]), 200


@staff_bp.patch("/treks/<int:trek_id>/participants/<int:booking_id>")
@role_required("staff")
def update_participant(trek_id, booking_id):
    trek, err = get_assigned_trek_or_error(trek_id)
    if err:
        return err

    booking = Booking.query.filter_by(id=booking_id, trek_id=trek.id).first()
    if not booking:
        return jsonify({"error": "booking not found"}), 404

    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in BOOKING_ALLOWED_STATUS:
        return jsonify({"error": "status must be Booked, Cancelled, or Completed"}), 400

    previous = booking.status
    # Booked and Completed rows hold a seat; Cancelled rows do not
    held_before = previous in SEAT_HOLDING_STATUS
    held_after = status in SEAT_HOLDING_STATUS
    if held_after and not held_before:
        if trek.available_slots < 1:
            return jsonify({"error": "no available slots"}), 400
        trek.available_slots -= 1
        if booking.payment_status == "Refunded":
            booking.payment_status = "Pending"
    if held_before and not held_after:
        trek.available_slots += 1
    booking.status = status
    if status == "Cancelled" and booking.payment_status == "Paid":
        booking.payment_status = "Refunded"

    db.session.commit()
    invalidate_trek_related()
    return jsonify(participant_to_dict(booking)), 200
