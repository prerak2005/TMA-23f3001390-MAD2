import app.cache as cache


class FakeRedis:
    def __init__(self):
        self.deleted = []

    def scan_iter(self, match=None, count=None):
        return iter(["tma:old:key"])

    def delete(self, *keys):
        self.deleted.extend(keys)


def test_unreachable_redis_is_not_retried_on_every_call(app, monkeypatch):
    attempts = []

    def fail(url):
        attempts.append(url)
        raise ConnectionError("down")

    monkeypatch.setattr(cache, "_try_connect", fail)
    app.config["CACHE_REDIS_URL"] = "redis://127.0.0.1:6379/1"

    with app.app_context():
        cache.init_cache(app)
        assert len(attempts) == 1  # tests never run the WSL probe

        for _ in range(5):
            assert cache._ensure() is False
        assert len(attempts) == 1  # no retry inside RETRY_SECONDS

        cache._last_try -= cache.RETRY_SECONDS + 1
        assert cache._ensure() is False
        assert len(attempts) == 2  # retried once the wait was over


def test_wsl_probe_skipped_when_local_redis_works(app, monkeypatch):
    fake = FakeRedis()
    probes = []
    monkeypatch.setattr(cache, "_try_connect", lambda url: fake)
    monkeypatch.setattr(cache, "_wsl_url", lambda url: probes.append(url))
    app.config["CACHE_REDIS_URL"] = "redis://127.0.0.1:6379/1"
    app.config["TESTING"] = False

    with app.app_context():
        cache.init_cache(app)

    assert cache.cache_available()
    assert probes == []
    # Old entries are cleared on connect
    assert fake.deleted == ["tma:old:key"]
    cache._client = None
