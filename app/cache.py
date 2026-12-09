import json
import subprocess

import redis
from flask import current_app, jsonify, request

_client = None
_url = None


def _try_connect(url):
    client = redis.from_url(
        url,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    client.ping()
    return client


def _wsl_url(url):
    # Windows often cannot reach WSL Redis on 127.0.0.1; try the WSL VM IP.
    try:
        out = subprocess.check_output(
            ["wsl", "-e", "hostname", "-I"], text=True, timeout=15
        )
        ip = out.strip().split()[0]
    except Exception:
        return None
    if not ip:
        return None
    return url.replace("127.0.0.1", ip).replace("localhost", ip)


def init_cache(app=None):
    global _client, _url
    if app is None:
        app = current_app
    configured = app.config.get("CACHE_REDIS_URL")
    _client = None
    _url = None
    if not configured:
        return

    urls = [configured]
    # Skip slow WSL probe during tests
    if not app.config.get("TESTING") and (
        "127.0.0.1" in configured or "localhost" in configured
    ):
        fallback = _wsl_url(configured)
        if fallback and fallback not in urls:
            urls.append(fallback)

    for url in urls:
        try:
            _client = _try_connect(url)
            _url = url
            return
        except Exception:
            continue


def cache_available():
    return _client is not None


def _ensure():
    if _client is None:
        try:
            init_cache()
        except Exception:
            return False
    return _client is not None


def make_cache_key(prefix, user_id=None):
    parts = [prefix]
    if user_id is not None:
        parts.append(str(user_id))
    items = sorted(request.args.items())
    if items:
        parts.append("&".join(f"{k}={v}" for k, v in items))
    return "tma:" + ":".join(parts)


def cache_get(key):
    if not _ensure():
        return None
    try:
        raw = _client.get(key)
    except Exception:
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def cache_set(key, value, ttl):
    if not _ensure():
        return False
    try:
        _client.setex(key, int(ttl), json.dumps(value))
        return True
    except Exception:
        return False


def invalidate_prefixes(*prefixes):
    if not _ensure() or not prefixes:
        return
    try:
        keys = []
        for prefix in prefixes:
            pattern = "tma:" + prefix + "*"
            for key in _client.scan_iter(match=pattern, count=100):
                keys.append(key)
        if keys:
            _client.delete(*keys)
    except Exception:
        return


def try_cached_response(prefix, user_id=None, status=200):
    """Return (response, status) on HIT, else None so the caller can query DB."""
    if not _ensure():
        return None
    key = make_cache_key(prefix, user_id=user_id)
    cached = cache_get(key)
    if cached is None:
        return None
    resp = jsonify(cached)
    resp.headers["X-Cache"] = "HIT"
    return resp, status


def cached_json(prefix, payload, ttl, user_id=None, status=200):
    key = make_cache_key(prefix, user_id=user_id)
    if not _ensure():
        resp = jsonify(payload)
        resp.headers["X-Cache"] = "BYPASS"
        return resp, status

    cache_set(key, payload, ttl)
    resp = jsonify(payload)
    resp.headers["X-Cache"] = "MISS"
    return resp, status


def ttl_from_config(name, default):
    try:
        return int(current_app.config.get(name, default))
    except (TypeError, ValueError):
        return default


def invalidate_trek_related():
    invalidate_prefixes(
        "user:treks",
        "admin:treks",
        "admin:stats",
        "admin:bookings",
        "staff:dashboard",
        "user:bookings",
        "admin:analytics",
        "public:stats",
    )

