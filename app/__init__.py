import os

from flask import Flask, render_template
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy

from config import Config

db = SQLAlchemy()
jwt = JWTManager()

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def create_app(config_class=Config):
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "frontend", "templates"),
        static_folder=os.path.join(BASE_DIR, "frontend", "static"),
    )
    app.config.from_object(config_class)

    db.init_app(app)
    jwt.init_app(app)

    from app.cache import init_cache

    init_cache(app)

    # Import models so create_all() knows about every table
    from app import models  # noqa: F401

    from app.admin import admin_bp
    from app.auth import auth_bp
    from app.jobs import jobs_bp
    from app.public import public_bp
    from app.staff import staff_bp
    from app.user import user_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(public_bp)

    from app.celery_app import init_celery

    init_celery(app)

    @app.route("/")
    def index():
        return render_template("index.html")

    with app.app_context():
        db.create_all()
        from app.seed_admin import seed_admin
        from app.seed_dummy import seed_dummy_data
        from app.seed_staff_demo import seed_staff_demo

        seed_admin()
        seed_staff_demo()
        if app.config.get("SEED_DUMMY_DATA"):
            seed_dummy_data()

    return app
