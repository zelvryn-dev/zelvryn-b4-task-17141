"""Per tenant concurrency quotas and resumable upload planning.

Encode capacity is shared, so admission is a counting problem, not a
locking problem: each tenant holds at most its quota of running jobs
and excess work waits in submission order. All operations are O(1)
or O(waiting) with small constants, keeping scheduler latency far
below encode latency. Upload resume planning is pure arithmetic over
the received chunk set, so a reconnecting client learns exactly which
byte ranges are still missing.
"""
import math


class QuotaScheduler:
    """FIFO admission under per tenant concurrency caps."""

    def __init__(self, quotas, default_quota=2):
        if default_quota <= 0:
            raise ValueError("default_quota must be positive")
        self._quotas = dict(quotas)
        self._default = int(default_quota)
        self._running = {}
        self._waiting = []

    def quota_for(self, tenant):
        return int(self._quotas.get(tenant, self._default))

    def submit(self, job_id, tenant):
        """Admit now if the tenant has a free slot, else queue FIFO."""
        running = self._running.setdefault(tenant, [])
        if job_id in running or any(j == job_id for j, _t in self._waiting):
            raise ValueError("duplicate job: %r" % (job_id,))
        if len(running) < self.quota_for(tenant):
            running.append(job_id)
            return "running"
        self._waiting.append((job_id, tenant))
        return "waiting"

    def complete(self, job_id):
        """Release a slot and promote the first waiting job that fits."""
        for tenant, running in self._running.items():
            if job_id in running:
                running.remove(job_id)
                break
        else:
            raise ValueError("job is not running: %r" % (job_id,))
        promoted = []
        still_waiting = []
        for waiting_id, tenant in self._waiting:
            running = self._running.setdefault(tenant, [])
            if len(running) < self.quota_for(tenant):
                running.append(waiting_id)
                promoted.append(waiting_id)
            else:
                still_waiting.append((waiting_id, tenant))
        self._waiting = still_waiting
        return promoted

    def snapshot(self):
        return {
            "running": {t: list(ids) for t, ids in sorted(
                self._running.items()) if ids},
            "waiting": [job_id for job_id, _t in self._waiting],
            "quotas": {t: self.quota_for(t) for t in sorted(
                set(self._quotas) | set(self._running))},
        }


class TokenBucket:
    """Rate limiter with explicit clock input for deterministic tests."""

    def __init__(self, capacity, refill_per_s):
        if capacity <= 0 or refill_per_s < 0:
            raise ValueError("capacity must be positive, refill non negative")
        self.capacity = float(capacity)
        self.refill_per_s = float(refill_per_s)
        self._tokens = float(capacity)
        self._last_s = None

    def allow(self, now_s, cost=1.0):
        if self._last_s is not None and now_s > self._last_s:
            gained = (now_s - self._last_s) * self.refill_per_s
            self._tokens = min(self.capacity, self._tokens + gained)
        self._last_s = now_s
        if self._tokens >= cost:
            self._tokens -= cost
            return True
        return False

    @property
    def tokens(self):
        return self._tokens


def plan_upload_resume(total_bytes, chunk_bytes, received_chunks):
    """Missing chunk indexes and byte ranges for a chunked upload."""
    if total_bytes < 0 or chunk_bytes <= 0:
        raise ValueError("total_bytes non negative, chunk_bytes positive")
    chunk_count = int(math.ceil(total_bytes / chunk_bytes)) if total_bytes else 0
    received = {int(i) for i in received_chunks if 0 <= int(i) < chunk_count}
    missing = [i for i in range(chunk_count) if i not in received]
    ranges = []
    for index in missing:
        start = index * chunk_bytes
        ranges.append({"chunk": index, "start": start,
                       "end": min(total_bytes, start + chunk_bytes)})
    resume_offset = ranges[0]["start"] if ranges else total_bytes
    return {"chunk_count": chunk_count, "received": sorted(received),
            "missing": missing, "missing_ranges": ranges,
            "resume_offset": resume_offset,
            "complete": not missing}
