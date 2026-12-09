import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-tma-v2-change-me-in-production")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = "sqlite:///tma.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ADMIN_EMAIL = "admin@tma.local"
    ADMIN_PASSWORD = "Admin@123"
    ADMIN_NAME = "System Admin"

    # Use 127.0.0.1 (not localhost) so Windows prefers IPv4 over ::1
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get(
        "CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/0"
    )
    # Set CELERY_TASK_ALWAYS_EAGER=1 to run tasks in-process (no worker needed)
    CELERY_TASK_ALWAYS_EAGER = os.environ.get("CELERY_TASK_ALWAYS_EAGER", "").lower() in (
        "1",
        "true",
        "yes",
    )
    REMINDER_DAYS_AHEAD = int(os.environ.get("REMINDER_DAYS_AHEAD", "1"))
    WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")

    # API cache on Redis DB 1 (Celery stays on DB 0)
    CACHE_REDIS_URL = os.environ.get("CACHE_REDIS_URL", "redis://127.0.0.1:6379/1")
    CACHE_TTL_TREKS = int(os.environ.get("CACHE_TTL_TREKS", "60"))
    CACHE_TTL_LISTS = int(os.environ.get("CACHE_TTL_LISTS", "30"))
    CACHE_TTL_REPORTS = int(os.environ.get("CACHE_TTL_REPORTS", "15"))
    CACHE_TTL_PUBLIC = int(os.environ.get("CACHE_TTL_PUBLIC", "60"))

    # Simulated payment: fee = duration_days * TREK_FEE_PER_DAY (INR)
    TREK_FEE_PER_DAY = int(os.environ.get("TREK_FEE_PER_DAY", "1500"))

    # Create dummy staff/trekkers/treks/bookings on startup (set SEED_DUMMY_DATA=0 to skip)
    SEED_DUMMY_DATA = os.environ.get("SEED_DUMMY_DATA", "1") == "1"



