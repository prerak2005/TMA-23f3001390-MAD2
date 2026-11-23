from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from config import Config

db = SQLAlchemy()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)

    # Import models so create_all() knows about every table
    from app import models  # noqa: F401

    with app.app_context():
        db.create_all()
        from app.seed_admin import seed_admin

        seed_admin()

    return app
