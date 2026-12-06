from celery import Celery

from config import Config

celery = Celery(
    "tma",
    broker=Config.CELERY_BROKER_URL,
    backend=Config.CELERY_RESULT_BACKEND,
)


def init_celery(app):
    from celery.schedules import crontab

    celery.conf.update(
        broker_url=app.config.get("CELERY_BROKER_URL", Config.CELERY_BROKER_URL),
        result_backend=app.config.get(
            "CELERY_RESULT_BACKEND", Config.CELERY_RESULT_BACKEND
        ),
        task_always_eager=app.config.get(
            "CELERY_TASK_ALWAYS_EAGER", Config.CELERY_TASK_ALWAYS_EAGER
        ),
        task_eager_propagates=True,
        task_track_started=True,
        timezone="UTC",
        enable_utc=True,
        broker_connection_retry_on_startup=True,
        redis_socket_connect_timeout=5,
        redis_socket_timeout=5,
        beat_schedule={
            "daily-trek-reminders": {
                "task": "app.tasks.send_daily_trek_reminders",
                "schedule": crontab(hour=9, minute=0),
            },
            "monthly-admin-report": {
                "task": "app.tasks.generate_monthly_admin_report",
                "schedule": crontab(day_of_month=1, hour=8, minute=0),
            },
        },
    )

    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
    return celery


# Worker entry: celery -A app.celery_app.celery worker -l info --pool=solo
from app import create_app

flask_app = create_app()
init_celery(flask_app)

# Register tasks after celery + app context are ready
import app.tasks  # noqa: E402, F401
