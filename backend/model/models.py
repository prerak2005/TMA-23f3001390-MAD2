from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app import db


# One table for admin, staff, and trekker (role tells them apart)
class User(db.Model):
    __tablename__ = "users"

    # Basic identity
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

    # Login credentials (store hash, never plain password)
    password_hash = db.Column(db.String(255), nullable=False)

    # Role and contact
    role = db.Column(db.String(20), nullable=False, default="trekker")
    phone = db.Column(db.String(20), nullable=True)

    # Account status flags used by admin later
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_blacklisted = db.Column(db.Boolean, nullable=False, default=False)

    # When the account was created
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
