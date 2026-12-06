import os

from flask import Blueprint, current_app, jsonify, send_file

from app.decorators import role_required

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api")


def _reports_dir():
    base = os.path.abspath(os.path.join(current_app.root_path, "..", "instance", "reports"))
    os.makedirs(base, exist_ok=True)
    return base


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


@jobs_bp.post("/admin/reports/monthly")
@role_required("admin")
def trigger_monthly_report():
    from flask import request

    from app.tasks import generate_monthly_admin_report

    data = request.get_json(silent=True) or {}
    year = data.get("year")
    month = data.get("month")
    async_result = generate_monthly_admin_report.delay(year=year, month=month)
    payload = {"task_id": async_result.id, "status": "queued"}
    if async_result.successful():
        payload["status"] = "completed"
        payload["result"] = async_result.get()
    return jsonify(payload), 202


@jobs_bp.get("/admin/reports")
@role_required("admin")
def list_reports():
    folder = _reports_dir()
    files = []
    for name in sorted(os.listdir(folder), reverse=True):
        if not (name.endswith(".html") or name.endswith(".pdf")):
            continue
        path = os.path.join(folder, name)
        files.append(
            {
                "name": name,
                "size": os.path.getsize(path),
                "modified": os.path.getmtime(path),
            }
        )
    return jsonify(files), 200


@jobs_bp.get("/admin/reports/<path:filename>")
@role_required("admin")
def download_report(filename):
    folder = _reports_dir()
    safe = os.path.basename(filename)
    path = os.path.join(folder, safe)
    if not os.path.isfile(path):
        return jsonify({"error": "report not found"}), 404
    return send_file(path, as_attachment=True, download_name=safe)
