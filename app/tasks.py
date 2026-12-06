from app.celery_app import celery


@celery.task(name="app.tasks.ping")
def ping():
    return {"ok": True, "message": "celery worker is up"}
