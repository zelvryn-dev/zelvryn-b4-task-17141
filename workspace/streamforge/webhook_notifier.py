"""Signed webhook notifications for job lifecycle events.

Delivery is at least once, so every payload carries a deterministic
event id derived from its content and an HMAC SHA256 signature over
the canonical body. The signing key is always supplied by the caller
from configuration; nothing credential shaped lives in this module.
Backoff is a pure function of the attempt number, which keeps retry
schedules reproducible in tests.
"""
import hashlib
import hmac

from .media_models import canonical_json, sha256_hex

EVENT_TYPES = ("job.queued", "job.packaged", "job.failed")


def build_payload(event_type, job_id, tenant, detail=None, logical_ts=0):
    """Build the canonical webhook body for one lifecycle event."""
    if event_type not in EVENT_TYPES:
        raise ValueError("unknown event type: %r" % (event_type,))
    body = {"event": event_type, "job_id": str(job_id),
            "tenant": str(tenant), "detail": dict(detail or {}),
            "logical_ts": int(logical_ts)}
    body["event_id"] = sha256_hex(body)[:32]
    return body


def sign_payload(body, signing_key):
    """HMAC SHA256 hex signature over the canonical payload body."""
    if not signing_key:
        raise ValueError("signing key is required")
    message = canonical_json(body).encode("utf-8")
    return hmac.new(str(signing_key).encode("utf-8"), message,
                    hashlib.sha256).hexdigest()


def verify_signature(body, signing_key, signature):
    """Constant time signature check for inbound acknowledgements."""
    expected = sign_payload(body, signing_key)
    return hmac.compare_digest(expected, str(signature))


def backoff_ms(attempt, base_ms=500, cap_ms=60000):
    """Exponential delivery backoff, deterministic per attempt."""
    if attempt < 0:
        raise ValueError("attempt must be non negative")
    return min(cap_ms, base_ms * (2 ** attempt))


class DeliveryLog:
    """In memory record of attempted deliveries, newest last."""

    def __init__(self):
        self._entries = []

    def record(self, body, signature, status_code, attempt=0):
        entry = {"event_id": body["event_id"], "event": body["event"],
                 "job_id": body["job_id"], "signature": signature,
                 "status_code": int(status_code), "attempt": int(attempt),
                 "next_retry_ms": (None if 200 <= status_code < 300
                                   else backoff_ms(attempt))}
        self._entries.append(entry)
        return entry

    def entries(self):
        return list(self._entries)

    def summary(self):
        delivered = sum(1 for e in self._entries
                        if 200 <= e["status_code"] < 300)
        return {"attempts": len(self._entries), "delivered": delivered,
                "pending_retry": len(self._entries) - delivered}
