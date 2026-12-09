from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

from app import analytics, db
from app.cache import (
    cached_json,
    invalidate_prefixes,
    invalidate_trek_related,
    try_cached_response,
    ttl_from_config,
)
from app.decorators import role_required
from app.models import Booking, StaffProfile, Trek, User
from app.validators import is_valid_email, password_error

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

ALLOWED_DIFFICULTY = {"Easy", "Moderate", "Hard"}
ALLOWED_STATUS = {"Pending", "Approved", "Open", "Closed", "Ongoing", "Completed"}


def trek_to_dict(trek):
    return {
        "id": trek.id,
        "name": trek.name,
        "location": trek.location,
        "difficulty": trek.difficulty,
        "duration_days": trek.duration_days,
        "available_slots": trek.available_slots,
        "description": trek.description,
        "assigned_staff_id": trek.assigned_staff_id,
        "assigned_staff_name": trek.assigned_staff.name if trek.assigned_staff else None,
        "status": trek.status,
        "start_date": trek.start_date.isoformat() if trek.start_date else None,
        "end_date": trek.end_date.isoformat() if trek.end_date else None,
        "created_at": trek.created_at.isoformat() if trek.created_at else None,
    }


def parse_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, str):
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    return value


def apply_trek_fields(trek, data, required=False):
    name = (data.get("name") or "").strip() if "name" in data or required else None
    location = (data.get("location") or "").strip() if "location" in data or required else None
    difficulty = data.get("difficulty") if "difficulty" in data or required else None
    duration_days = data.get("duration_days") if "duration_days" in data or required else None
    available_slots = data.get("available_slots") if "available_slots" in data or required else None
    status = data.get("status") if "status" in data or required else None

    if required:
        if not name or not location or not difficulty or duration_days is None:
            return "name, location, difficulty, and duration_days are required"
        if available_slots is None:
            available_slots = 0
        if not status:
            status = "Pending"

    if name is not None:
        if not name:
            return "name cannot be empty"
        trek.name = name
    if location is not None:
        if not location:
            return "location cannot be empty"
        trek.location = location
    if difficulty is not None:
        if difficulty not in ALLOWED_DIFFICULTY:
            return "difficulty must be Easy, Moderate, or Hard"
        trek.difficulty = difficulty
    if duration_days is not None:
        try:
            duration_days = int(duration_days)
        except (TypeError, ValueError):
            return "duration_days must be an integer"
        if duration_days < 1:
            return "duration_days must be at least 1"
        trek.duration_days = duration_days
    if available_slots is not None:
        try:
            available_slots = int(available_slots)
        except (TypeError, ValueError):
            return "available_slots must be an integer"
        if available_slots < 0:
            return "available_slots cannot be negative"
        trek.available_slots = available_slots
    if status is not None:
        if status not in ALLOWED_STATUS:
            return "invalid trek status"
        trek.status = status
    if "description" in data:
        trek.description = data.get("description")
    if "start_date" in data:
        try:
            trek.start_date = parse_date(data.get("start_date"))
        except ValueError:
            return "start_date must be YYYY-MM-DD"
    if "end_date" in data:
        try:
            trek.end_date = parse_date(data.get("end_date"))
        except ValueError:
            return "end_date must be YYYY-MM-DD"
    if trek.start_date and trek.end_date and trek.end_date < trek.start_date:
        return "end_date must be on or after start_date"
    return None


@admin_bp.get("/ping")
@role_required("admin")
def admin_ping():
    return jsonify({"ok": True, "role": "admin"}), 200


@admin_bp.get("/stats")
@role_required("admin")
def admin_stats():
    hit = try_cached_response("admin:stats")
    if hit:
        return hit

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

    payload = {
        "total_treks": total_treks,
        "total_users": total_users,
        "total_staff": total_staff,
        "total_bookings": total_bookings,
        "treks_by_status": treks_by_status,
    }
    return cached_json("admin:stats", payload, ttl_from_config("CACHE_TTL_LISTS", 30))


@admin_bp.get("/analytics")
@role_required("admin")
def admin_analytics():
    hit = try_cached_response("admin:analytics")
    if hit:
        return hit

    payload = {
        "popular_treks": analytics.popular_treks(),
        "participation_by_trek": analytics.participation_by_trek(),
        "booking_trends": analytics.booking_trends(),
        "monthly_participation": analytics.monthly_participation(),
        "difficulty_breakdown": analytics.difficulty_breakdown(),
        "payment_summary": analytics.payment_summary(),
    }
    return cached_json("admin:analytics", payload, ttl_from_config("CACHE_TTL_LISTS", 30))


@admin_bp.get("/treks")
@role_required("admin")
def list_treks():
    hit = try_cached_response("admin:treks")
    if hit:
        return hit

    q = (request.args.get("q") or "").strip()
    query = Trek.query.options(joinedload(Trek.assigned_staff))
    if q:
        filters = [Trek.name.ilike(f"%{q}%"), Trek.location.ilike(f"%{q}%")]
        if q.isdigit():
            filters.append(Trek.id == int(q))
        query = query.filter(or_(*filters))
    treks = query.order_by(Trek.id.desc()).all()
    payload = [trek_to_dict(t) for t in treks]
    return cached_json("admin:treks", payload, ttl_from_config("CACHE_TTL_TREKS", 60))


@admin_bp.post("/treks")
@role_required("admin")
def create_trek():
    data = request.get_json(silent=True) or {}
    trek = Trek(
        name="",
        location="",
        difficulty="Easy",
        duration_days=1,
        available_slots=0,
        status="Pending",
    )
    error = apply_trek_fields(trek, data, required=True)
    if error:
        return jsonify({"error": error}), 400
    db.session.add(trek)
    db.session.commit()
    invalidate_trek_related()
    return jsonify(trek_to_dict(trek)), 201


@admin_bp.get("/treks/<int:trek_id>")
@role_required("admin")
def get_trek(trek_id):
    hit = try_cached_response("admin:treks:" + str(trek_id))
    if hit:
        return hit
    trek = Trek.query.options(joinedload(Trek.assigned_staff)).get(trek_id)
    if not trek:
        return jsonify({"error": "trek not found"}), 404
    return cached_json(
        "admin:treks:" + str(trek_id),
        trek_to_dict(trek),
        ttl_from_config("CACHE_TTL_TREKS", 60),
    )


@admin_bp.put("/treks/<int:trek_id>")
@role_required("admin")
def update_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({"error": "trek not found"}), 404
    data = request.get_json(silent=True) or {}
    error = apply_trek_fields(trek, data, required=False)
    if error:
        return jsonify({"error": error}), 400
    db.session.commit()
    invalidate_trek_related()
    return jsonify(trek_to_dict(trek)), 200


@admin_bp.delete("/treks/<int:trek_id>")
@role_required("admin")
def delete_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({"error": "trek not found"}), 404

    booked = Booking.query.filter_by(trek_id=trek.id, status="Booked").count()
    if booked:
        return jsonify({
            "error": "cannot delete trek with Booked bookings; close or cancel first"
        }), 400

    db.session.delete(trek)
    db.session.commit()
    invalidate_trek_related()
    return jsonify({"ok": True}), 200


def staff_to_dict(user):
    profile = user.staff_profile
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "is_active": user.is_active,
        "is_blacklisted": user.is_blacklisted,
        "contact_details": profile.contact_details if profile else None,
        "profile_status": profile.status if profile else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@admin_bp.get("/staff")
@role_required("admin")
def list_staff():
    hit = try_cached_response("admin:staff")
    if hit:
        return hit

    q = (request.args.get("q") or "").strip()
    query = User.query.filter_by(role="staff")
    if q:
        filters = [User.name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")]
        if q.isdigit():
            filters.append(User.id == int(q))
        query = query.filter(or_(*filters))
    staff_users = query.order_by(User.id.desc()).all()
    payload = [staff_to_dict(u) for u in staff_users]
    return cached_json("admin:staff", payload, ttl_from_config("CACHE_TTL_LISTS", 30))


@admin_bp.post("/staff")
@role_required("admin")
def create_staff():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    phone = (data.get("phone") or "").strip() or None
    contact_details = (data.get("contact_details") or "").strip() or None

    if not name or not email or not password:
        return jsonify({"error": "name, email, and password are required"}), 400
    if not is_valid_email(email):
        return jsonify({"error": "email format is invalid"}), 400
    pwd_err = password_error(password)
    if pwd_err:
        return jsonify({"error": pwd_err}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email already registered"}), 409

    user = User(name=name, email=email, role="staff", phone=phone)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    profile = StaffProfile(user_id=user.id, contact_details=contact_details, status="active")
    db.session.add(profile)
    db.session.commit()
    invalidate_prefixes("admin:staff", "admin:users", "admin:stats")
    return jsonify(staff_to_dict(user)), 201


@admin_bp.patch("/staff/<int:user_id>")
@role_required("admin")
def update_staff(user_id):
    user = User.query.filter_by(id=user_id, role="staff").first()
    if not user:
        return jsonify({"error": "staff not found"}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "name cannot be empty"}), 400
        user.name = name
    if "phone" in data:
        user.phone = (data.get("phone") or "").strip() or None
    if "is_active" in data:
        user.is_active = bool(data.get("is_active"))
    if "is_blacklisted" in data:
        user.is_blacklisted = bool(data.get("is_blacklisted"))

    profile = user.staff_profile
    if profile is None:
        profile = StaffProfile(user_id=user.id, status="active")
        db.session.add(profile)

    if "contact_details" in data:
        profile.contact_details = (data.get("contact_details") or "").strip() or None
    if "profile_status" in data:
        status = data.get("profile_status")
        if status not in ("active", "inactive"):
            return jsonify({"error": "profile_status must be active or inactive"}), 400
        profile.status = status
    elif "is_active" in data:
        profile.status = "active" if user.is_active else "inactive"

    db.session.commit()
    invalidate_prefixes(
        "admin:staff",
        "admin:users",
        "admin:treks",
        "admin:bookings",
        "user:bookings",
        "staff:dashboard",
    )
    return jsonify(staff_to_dict(user)), 200


@admin_bp.patch("/treks/<int:trek_id>/assign")
@role_required("admin")
def assign_staff_to_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({"error": "trek not found"}), 404

    data = request.get_json(silent=True) or {}
    if "assigned_staff_id" not in data:
        return jsonify({"error": "assigned_staff_id is required (use null to clear)"}), 400

    staff_id = data.get("assigned_staff_id")
    if staff_id is None:
        trek.assigned_staff_id = None
        db.session.commit()
        invalidate_trek_related()
        return jsonify(trek_to_dict(trek)), 200

    try:
        staff_id = int(staff_id)
    except (TypeError, ValueError):
        return jsonify({"error": "assigned_staff_id must be an integer or null"}), 400

    staff = User.query.get(staff_id)
    if not staff or staff.role != "staff":
        return jsonify({"error": "assigned user must be staff"}), 400
    if not staff.is_active or staff.is_blacklisted:
        return jsonify({"error": "staff is inactive or blacklisted"}), 400

    trek.assigned_staff_id = staff.id
    db.session.commit()
    invalidate_trek_related()
    return jsonify(trek_to_dict(trek)), 200


def user_to_dict(user):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "is_active": user.is_active,
        "is_blacklisted": user.is_blacklisted,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def booking_to_dict(booking):
    return {
        "id": booking.id,
        "user_id": booking.user_id,
        "user_name": booking.user.name if booking.user else None,
        "user_email": booking.user.email if booking.user else None,
        "trek_id": booking.trek_id,
        "trek_name": booking.trek.name if booking.trek else None,
        "booking_date": booking.booking_date.isoformat() if booking.booking_date else None,
        "status": booking.status,
        "payment_status": booking.payment_status,
    }


@admin_bp.get("/users")
@role_required("admin")
def list_users():
    hit = try_cached_response("admin:users")
    if hit:
        return hit

    q = (request.args.get("q") or "").strip()
    query = User.query.filter_by(role="trekker")
    if q:
        filters = [User.name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")]
        if q.isdigit():
            filters.append(User.id == int(q))
        query = query.filter(or_(*filters))
    users = query.order_by(User.id.desc()).all()
    payload = [user_to_dict(u) for u in users]
    return cached_json("admin:users", payload, ttl_from_config("CACHE_TTL_LISTS", 30))


@admin_bp.patch("/users/<int:user_id>")
@role_required("admin")
def update_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "user not found"}), 404
    if user.role == "admin":
        return jsonify({"error": "cannot modify admin account"}), 400

    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        user.is_active = bool(data.get("is_active"))
    if "is_blacklisted" in data:
        user.is_blacklisted = bool(data.get("is_blacklisted"))
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "name cannot be empty"}), 400
        user.name = name
    if "phone" in data:
        user.phone = (data.get("phone") or "").strip() or None

    db.session.commit()
    invalidate_prefixes("admin:users", "admin:staff", "admin:bookings", "user:bookings")
    return jsonify(user_to_dict(user)), 200


@admin_bp.get("/bookings")
@role_required("admin")
def list_bookings():
    hit = try_cached_response("admin:bookings")
    if hit:
        return hit

    status = (request.args.get("status") or "").strip()
    q = (request.args.get("q") or "").strip()
    trek_id = (request.args.get("trek_id") or "").strip()

    query = (
        Booking.query.options(joinedload(Booking.user), joinedload(Booking.trek))
        .join(User, Booking.user_id == User.id)
        .join(Trek, Booking.trek_id == Trek.id)
    )

    if status:
        if status not in ("Booked", "Cancelled", "Completed"):
            return jsonify({"error": "invalid booking status"}), 400
        query = query.filter(Booking.status == status)

    if trek_id:
        if not trek_id.isdigit():
            return jsonify({"error": "trek_id must be an integer"}), 400
        query = query.filter(Booking.trek_id == int(trek_id))

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(User.name.ilike(like), User.email.ilike(like), Trek.name.ilike(like))
        )

    bookings = query.order_by(Booking.id.desc()).all()
    payload = [booking_to_dict(b) for b in bookings]
    return cached_json("admin:bookings", payload, ttl_from_config("CACHE_TTL_LISTS", 30))
