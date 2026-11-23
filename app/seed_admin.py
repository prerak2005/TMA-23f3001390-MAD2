from app import db
from app.models import User
from flask import current_app


def seed_admin():
    """Create the one Admin account if it does not exist yet."""
    email = current_app.config["ADMIN_EMAIL"]
    existing = User.query.filter_by(email=email).first()
    if existing:
        return existing

    admin = User(
        name=current_app.config["ADMIN_NAME"],
        email=email,
        role="admin",
        is_active=True,
        is_blacklisted=False,
    )
    admin.set_password(current_app.config["ADMIN_PASSWORD"])
    db.session.add(admin)
    db.session.commit()
    return admin
