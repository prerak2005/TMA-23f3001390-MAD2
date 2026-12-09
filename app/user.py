from datetime import date
from uuid import uuid4

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app import db
from app.analytics import trek_fee
from app.cache import (
    cached_json,
    invalidate_prefixes,
    invalidate_trek_related,
    try_cached_response,
    ttl_from_config,
)
from app.decorators import role_required
from app.models import Booking, Trek, User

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
    invalidate_prefixes("admin:users", "admin:bookings", "user:bookings")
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
    hit = try_cached_response("user:treks")
    if hit:
        return hit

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
    payload = [open_trek_to_dict(t) for t in treks]
    return cached_json("user:treks", payload, ttl_from_config("CACHE_TTL_TREKS", 60))


@user_bp.get("/treks/<int:trek_id>")
@role_required("trekker")
def get_open_trek(trek_id):
    hit = try_cached_response("user:treks:" + str(trek_id))
    if hit:
        return hit

    trek = Trek.query.get(trek_id)
    if not trek or trek.status != "Open":
        return jsonify({"error": "trek not found"}), 404
    return cached_json(
        "user:treks:" + str(trek_id),
        open_trek_to_dict(trek),
        ttl_from_config("CACHE_TTL_TREKS", 60),
    )


def trek_has_started(trek):
    if trek.status in ("Ongoing", "Completed"):
        return True
    return trek.start_date is not None and trek.start_date <= date.today()


def booking_to_dict(booking):
    trek = booking.trek
    staff = trek.assigned_staff if trek else None
    return {
        "id": booking.id,
        "trek_id": booking.trek_id,
        "trek_name": trek.name if trek else None,
        "trek_location": trek.location if trek else None,
        "trek_status": trek.status if trek else None,
        "difficulty": trek.difficulty if trek else None,
        "duration_days": trek.duration_days if trek else None,
        "start_date": trek.start_date.isoformat() if trek and trek.start_date else None,
        "end_date": trek.end_date.isoformat() if trek and trek.end_date else None,
        "assigned_staff_name": staff.name if staff else None,
        "booking_date": booking.booking_date.isoformat() if booking.booking_date else None,
        "status": booking.status,
        "payment_status": booking.payment_status,
        "fee": trek_fee(trek) if trek else 0,
        "can_cancel": booking.status == "Booked" and not (trek and trek_has_started(trek)),
    }


@user_bp.post("/treks/<int:trek_id>/book")
@role_required("trekker")
def book_trek(trek_id):
    user = current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404

    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({"error": "trek not found"}), 404
    if trek.status != "Open":
        return jsonify({"error": "trek is not open for booking"}), 400
    if trek.available_slots < 1:
        return jsonify({"error": "no available slots"}), 400

    existing = Booking.query.filter_by(user_id=user.id, trek_id=trek.id).first()
    if existing:
        if existing.status == "Booked":
            return jsonify({"error": "already booked this trek"}), 409
        if existing.status == "Completed":
            return jsonify({"error": "trek already completed for this user"}), 409
        # Cancelled -> reopen
        existing.status = "Booked"
        existing.payment_status = "Pending"
        trek.available_slots -= 1
        db.session.commit()
        invalidate_trek_related()
        return jsonify(booking_to_dict(existing)), 200

    booking = Booking(user_id=user.id, trek_id=trek.id, status="Booked")
    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()
    invalidate_trek_related()
    return jsonify(booking_to_dict(booking)), 201


@user_bp.get("/bookings")
@role_required("trekker")
def list_my_bookings():
    user = current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404

    hit = try_cached_response("user:bookings", user_id=user.id)
    if hit:
        return hit

    query = Booking.query.options(
        joinedload(Booking.trek).joinedload(Trek.assigned_staff)
    ).filter_by(user_id=user.id)
    status = (request.args.get("status") or "").strip()
    if status:
        query = query.filter_by(status=status)

    bookings = query.order_by(Booking.id.desc()).all()
    payload = [booking_to_dict(b) for b in bookings]
    return cached_json(
        "user:bookings",
        payload,
        ttl_from_config("CACHE_TTL_LISTS", 30),
        user_id=user.id,
    )


@user_bp.patch("/bookings/<int:booking_id>/cancel")
@role_required("trekker")
def cancel_booking(booking_id):
    user = current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404

    booking = Booking.query.filter_by(id=booking_id, user_id=user.id).first()
    if not booking:
        return jsonify({"error": "booking not found"}), 404
    if booking.status != "Booked":
        return jsonify({"error": "only Booked bookings can be cancelled"}), 400
    if booking.trek and trek_has_started(booking.trek):
        return jsonify({"error": "cannot cancel after the trek has started"}), 400

    booking.status = "Cancelled"
    if booking.payment_status == "Paid":
        booking.payment_status = "Refunded"
    trek = booking.trek
    if trek is not None:
        trek.available_slots += 1
    db.session.commit()
    invalidate_trek_related()
    return jsonify(booking_to_dict(booking)), 200


# Simulated payment: no real gateway, just marks the booking Paid
@user_bp.post("/bookings/<int:booking_id>/pay")
@role_required("trekker")
def pay_booking(booking_id):
    user = current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404

    booking = Booking.query.filter_by(id=booking_id, user_id=user.id).first()
    if not booking:
        return jsonify({"error": "booking not found"}), 404
    if booking.status != "Booked":
        return jsonify({"error": "only Booked bookings can be paid"}), 400
    if booking.payment_status == "Paid":
        return jsonify({"error": "booking is already paid"}), 409

    booking.payment_status = "Paid"
    db.session.commit()
    invalidate_trek_related()

    payload = booking_to_dict(booking)
    payload["transaction_ref"] = "SIM-" + uuid4().hex[:10].upper()
    return jsonify(payload), 200
