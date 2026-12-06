from flask import Blueprint, jsonify

from app.decorators import role_required

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api")


@jobs_bp.post("/admin/jobs/reminders/run")
@role_required("admin")
def run_reminders_now():
    from app.tasks import send_daily_trek_reminders

    async_result = send_daily_trek_reminders.delay()
    payload = {"task_id": async_result.id, "status": "queued"}
    if async_result.successful():
        payload["status"] = "completed"
        payload["result"] = async_result.get()
    return jsonify(payload), 202
