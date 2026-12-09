from datetime import date

from flask import Blueprint

from app import analytics
from app.cache import cached_json, try_cached_response, ttl_from_config
from app.models import Booking, Trek, User

public_bp = Blueprint("public", __name__, url_prefix="/api/public")


# Pre-login landing data: aggregates only, never user names/emails/phones
@public_bp.get("/stats")
def public_stats():
    hit = try_cached_response("public:stats")
    if hit:
        return hit

    upcoming = (
        Trek.query.filter(
            Trek.status == "Open",
            Trek.start_date.isnot(None),
            Trek.start_date >= date.today(),
        )
        .order_by(Trek.start_date.asc())
        .limit(6)
        .all()
    )

    payload = {
        "total_treks": Trek.query.count(),
        "open_treks": Trek.query.filter_by(status="Open").count(),
        "completed_treks": Trek.query.filter_by(status="Completed").count(),
        "total_trekkers": User.query.filter_by(role="trekker").count(),
        "completed_participations": Booking.query.filter_by(status="Completed").count(),
        "popular_treks": analytics.popular_treks(),
        "monthly_participation": analytics.monthly_participation(),
        "difficulty_breakdown": analytics.difficulty_breakdown(),
        "upcoming_treks": [
            {
                "id": t.id,
                "name": t.name,
                "location": t.location,
                "difficulty": t.difficulty,
                "duration_days": t.duration_days,
                "start_date": t.start_date.isoformat(),
                "available_slots": t.available_slots,
                "fee": analytics.trek_fee(t),
            }
            for t in upcoming
        ],
    }
    return cached_json("public:stats", payload, ttl_from_config("CACHE_TTL_PUBLIC", 60))
