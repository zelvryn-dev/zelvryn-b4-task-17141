"""Job summary cache backed by real Redis when configured.

Cache reads sit on the control plane hot path, so every operation is
a single Redis command with a short socket timeout: ping for health,
setex for job summaries with a bounded TTL, sadd for checkpoint done
sets, get and delete for readback and invalidation. When REDIS_HOST
is present the client is redis.Redis over TCP. Without it, an
in-process memory cache with the same surface keeps offline unit
tests deterministic. Clients are closed in finally blocks and each
summary is written exactly once per create, never duplicated.
"""
import json
import os
import time

from .media_models import canonical_json

DEFAULT_TTL_S = 300


def cache_settings(env=None):
    env = os.environ if env is None else env
    return {
        "host": env.get("REDIS_HOST") or "",
        "port": int(env.get("REDIS_PORT") or 6379),
    }


class MemoryCache:
    """Offline cache with TTL semantics matching the Redis surface."""

    def __init__(self, clock=None):
        self._values = {}
        self._sets = {}
        self._clock = clock or time.monotonic

    def ping(self):
        return True

    def setex(self, key, ttl_s, value):
        self._values[key] = (self._clock() + float(ttl_s), str(value))
        return True

    def get(self, key):
        entry = self._values.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if self._clock() >= expires_at:
            del self._values[key]
            return None
        return value

    def delete(self, *keys):
        removed = 0
        for key in keys:
            if self._values.pop(key, None) is not None:
                removed += 1
            if self._sets.pop(key, None) is not None:
                removed += 1
        return removed

    def sadd(self, key, *members):
        bucket = self._sets.setdefault(key, set())
        before = len(bucket)
        bucket.update(str(m) for m in members)
        return len(bucket) - before

    def smembers(self, key):
        return sorted(self._sets.get(key, set()))

    def ttl(self, key):
        entry = self._values.get(key)
        if entry is None:
            return -2
        remaining = int(entry[0] - self._clock())
        return remaining if remaining > 0 else -2

    def close(self):
        self._values.clear()
        self._sets.clear()


class RedisCache:
    """Real Redis client wrapper with bounded socket timeouts."""

    def __init__(self, env=None, client=None):
        if client is not None:
            self._client = client
        else:
            import redis

            settings = cache_settings(env)
            if not settings["host"]:
                raise ValueError("REDIS_HOST is not configured")
            self._client = redis.Redis(
                host=settings["host"],
                port=settings["port"],
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )

    def ping(self):
        return bool(self._client.ping())

    def setex(self, key, ttl_s, value):
        return bool(self._client.setex(key, int(ttl_s), str(value)))

    def get(self, key):
        return self._client.get(key)

    def delete(self, *keys):
        return int(self._client.delete(*keys)) if keys else 0

    def sadd(self, key, *members):
        return int(self._client.sadd(key, *[str(m) for m in members]))

    def smembers(self, key):
        return sorted(self._client.smembers(key))

    def ttl(self, key):
        return int(self._client.ttl(key))

    def close(self):
        try:
            self._client.close()
        finally:
            self._client = None


def open_cache(env=None):
    """Redis cache when REDIS_HOST is set, memory cache otherwise."""
    env = os.environ if env is None else env
    if env.get("REDIS_HOST"):
        return RedisCache(env)
    return MemoryCache()


def cache_health(env=None):
    """Probe PING on a fresh client when REDIS_HOST is set."""
    settings = cache_settings(env)
    if not settings["host"]:
        return {"configured": False, "ok": False}
    cache = RedisCache(env)
    try:
        return {"configured": True, "ok": cache.ping()}
    finally:
        cache.close()


def job_cache_key(job_id):
    return "streamforge:job:" + str(job_id)


def done_cache_key(job_id):
    return "streamforge:done:" + str(job_id)


def cache_job_summary(cache, job, done=(), ttl_s=DEFAULT_TTL_S):
    """Write one summary plus the done set, then read the summary back."""
    summary = {
        "id": job["id"],
        "tenant": job["tenant"],
        "title": job["title"],
        "state": job["state"],
        "done": sorted(done),
    }
    cache.setex(job_cache_key(job["id"]), ttl_s, canonical_json(summary))
    if done:
        cache.sadd(done_cache_key(job["id"]), *sorted(done))
    raw = cache.get(job_cache_key(job["id"]))
    return json.loads(raw) if raw else summary
