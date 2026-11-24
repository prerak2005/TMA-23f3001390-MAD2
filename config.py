import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-tma-v2-change-me-in-production")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = "sqlite:///tma.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ADMIN_EMAIL = "admin@tma.local"
    ADMIN_PASSWORD = "Admin@123"
    ADMIN_NAME = "System Admin"
