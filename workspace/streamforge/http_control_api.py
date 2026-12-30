"""Control plane HTTP API as a pure router plus a stdlib handler.

handle_request is a pure function over (method, path, body, store),
so routing, status codes and payload shapes are testable without a
socket and stay deterministic. The handler factory is the thin shell
that binds the router to http.server for the compose service path.
Request handling is O(1) besides the store lookup.
"""
import json
from http.server import BaseHTTPRequestHandler

from .sql_schema import schema_tables


def handle_request(method, path, body, store):
    """Route one control request and return (status, payload dict)."""
    method = str(method).upper()
    parts = [p for p in str(path).split("/") if p]
    body = dict(body or {})
    if method == "GET" and parts == ["health"]:
        counts = store.counts()
        return 200, {"status": "ok", "tables": schema_tables(),
                     "jobs": counts["jobs"],
                     "checkpoints": counts["checkpoints"]}
    if method == "POST" and parts == ["jobs"]:
        for field_name in ("id", "tenant", "title"):
            if not body.get(field_name):
                return 400, {"error": "missing field: " + field_name}
        if store.get_job(body["id"]) is not None:
            return 409, {"error": "job already exists"}
        job = store.create_job(body["id"], body["tenant"], body["title"],
                               body.get("manifest"))
        return 201, {"job": job}
    if method == "GET" and parts == ["jobs"]:
        return 200, {"jobs": store.list_jobs(body.get("tenant"))}
    if len(parts) == 2 and parts[0] == "jobs":
        job = store.get_job(parts[1])
        if job is None:
            return 404, {"error": "job not found"}
        if method == "GET":
            job = dict(job)
            job["done"] = store.done_set(parts[1])
            return 200, {"job": job}
        if method == "POST" and body.get("state"):
            if body["state"] not in ("queued", "running", "done", "failed"):
                return 400, {"error": "unknown state"}
            store.set_state(parts[1], body["state"])
            return 200, {"job": store.get_job(parts[1])}
        return 405, {"error": "method not allowed"}
    if (method == "POST" and len(parts) == 3 and parts[0] == "jobs"
            and parts[2] == "checkpoints"):
        if store.get_job(parts[1]) is None:
            return 404, {"error": "job not found"}
        if not body.get("segment_id") or not body.get("checksum"):
            return 400, {"error": "segment_id and checksum are required"}
        store.record_checkpoint(parts[1], body["segment_id"],
                                body["checksum"])
        return 201, {"done": store.done_set(parts[1])}
    return 404, {"error": "route not found"}


def make_handler(store):
    """Build a BaseHTTPRequestHandler subclass bound to one store."""

    class ControlHandler(BaseHTTPRequestHandler):
        def _dispatch(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError:
                body = {}
            status, payload = handle_request(method, self.path, body, store)
            data = json.dumps(payload, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def log_message(self, format, *args):
            pass

    return ControlHandler
