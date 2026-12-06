import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

from flask import current_app


CHANNELS = ("Email", "GChat", "SMS", "Webhook")


def _instance_dir():
    root = current_app.root_path
    # app/ -> project root instance/
    base = os.path.abspath(os.path.join(root, "..", "instance"))
    os.makedirs(base, exist_ok=True)
    return base


def _log_path():
    return os.path.join(_instance_dir(), "notifications.log")


def notify(channel, recipient, subject, message, extra=None):
    """Dispatch a notification. Email/GChat/SMS are logged; Webhook POSTs if URL set."""
    ts = datetime.now(timezone.utc).isoformat()
    payload = {
        "ts": ts,
        "channel": channel,
        "recipient": recipient,
        "subject": subject,
        "message": message,
    }
    if extra:
        payload["extra"] = extra

    line = json.dumps(payload, ensure_ascii=True)
    with open(_log_path(), "a", encoding="utf-8") as f:
        f.write(line + "\n")

    if channel == "Webhook":
        url = (current_app.config.get("WEBHOOK_URL") or "").strip()
        if url:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    payload["webhook_status"] = resp.status
            except urllib.error.URLError as exc:
                payload["webhook_error"] = str(exc)
                with open(_log_path(), "a", encoding="utf-8") as f:
                    f.write(json.dumps({"ts": ts, "channel": "Webhook", "error": str(exc)}) + "\n")

    return payload


def notify_all_channels(recipient, subject, message, phone=None, extra=None):
    results = []
    results.append(notify("Email", recipient, subject, message, extra=extra))
    results.append(notify("GChat", recipient, subject, message, extra=extra))
    results.append(
        notify("SMS", phone or recipient, subject, message, extra=extra)
    )
    results.append(notify("Webhook", recipient, subject, message, extra=extra))
    return results
