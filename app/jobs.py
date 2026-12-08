import os

from flask import Blueprint, current_app, jsonify, send_file
from flask_jwt_extended import get_jwt_identity

from app import db
from app.cache import cached_json, invalidate_prefixes, try_cached_response, ttl_from_config
from app.decorators import role_required
from app.models import ExportJob, User

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api")


def _reports_dir():
    base = os.path.abspath(os.path.join(current_app.root_path, "..", "instance", "reports"))
    os.makedirs(base, exist_ok=True)
    return base


def _current_user():
    return User.query.get(int(get_jwt_identity()))


def export_job_to_dict(job):
    return {
        "id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "download_ready": job.status == "completed" and bool(job.file_path),
    }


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
        invalidate_prefixes("admin:reports")
    return jsonify(payload), 202


@jobs_bp.get("/admin/reports")
@role_required("admin")
def list_reports():
    hit = try_cached_response("admin:reports")
    if hit:
        return hit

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
    return cached_json("admin:reports", files, ttl_from_config("CACHE_TTL_REPORTS", 15))


@jobs_bp.get("/admin/reports/<path:filename>")
@role_required("admin")
def download_report(filename):
    folder = _reports_dir()
    safe = os.path.basename(filename)
    path = os.path.join(folder, safe)
    if not os.path.isfile(path):
        return jsonify({"error": "report not found"}), 404
    return send_file(path, as_attachment=True, download_name=safe)


@jobs_bp.post("/user/exports/history.csv")
@role_required("trekker")
def start_history_csv_export():
    from app.tasks import export_user_history_csv

    user = _current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404

    job = ExportJob(user_id=user.id, job_type="csv_history", status="pending")
    db.session.add(job)
    db.session.commit()

    async_result = export_user_history_csv.delay(job.id)
    payload = export_job_to_dict(job)
    payload["task_id"] = async_result.id
    if async_result.successful():
        db.session.refresh(job)
        payload = export_job_to_dict(job)
        payload["task_id"] = async_result.id
        payload["result"] = async_result.get()
    return jsonify(payload), 202


@jobs_bp.get("/user/exports/<int:job_id>")
@role_required("trekker")
def get_export_job(job_id):
    user = _current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404
    job = ExportJob.query.filter_by(id=job_id, user_id=user.id).first()
    if not job:
        return jsonify({"error": "export not found"}), 404
    return jsonify(export_job_to_dict(job)), 200


@jobs_bp.get("/user/exports/<int:job_id>/download")
@role_required("trekker")
def download_export_job(job_id):
    user = _current_user()
    if not user:
        return jsonify({"error": "user not found"}), 404
    job = ExportJob.query.filter_by(id=job_id, user_id=user.id).first()
    if not job:
        return jsonify({"error": "export not found"}), 404
    if job.status != "completed" or not job.file_path or not os.path.isfile(job.file_path):
        return jsonify({"error": "export not ready"}), 400
    return send_file(
        job.file_path,
        as_attachment=True,
        download_name=os.path.basename(job.file_path),
        mimetype="text/csv",
    )
