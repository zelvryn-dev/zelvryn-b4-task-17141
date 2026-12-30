"""Real TCP HTTP service built on ThreadingHTTPServer.

The router stays a pure function in http_control_api. This module is
the socket shell: it binds a TCP port, parses JSON bodies, strips
query strings and hands each request to an injected dispatch
callable. Injection is the key contract. The service entry point
passes a late bound pipeline callback, so whichever implementation
of the public API is installed in core answers POST /pipeline, and
the health callback probes the real database and cache on every
request. Handler threads are daemonic and the server socket is
closed in a finally block by the caller.
"""
import json
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .cache_store import cache_job_summary
from .http_control_api import handle_request


def build_dispatch(store, cache=None, pipeline_fn=None):
    """Dispatch closure over the control router plus pipeline runs."""

    def dispatch(method, path, body):
        method = str(method).upper()
        body = dict(body or {})
        if method == "POST" and path == "/pipeline":
            if pipeline_fn is None:
                return 501, {"error": "pipeline callback not configured"}
            seed = int(body.get("seed") or 17141)
            result = pipeline_fn(seed)
            return 200, {
                "seed": result["seed"],
                "stats": result["stats"],
                "manifest_checksum": result["manifest"]["checksum"],
                "segments": len(result["manifest"]["segments"]),
                "guard_passed": result["guard"]["passed"],
            }
        status, payload = handle_request(method, path, body, store)
        if cache is not None and method == "POST" and path == "/jobs" \
                and status == 201:
            payload = dict(payload)
            payload["cached"] = cache_job_summary(
                cache, payload["job"], store.done_set(payload["job"]["id"]))
        if cache is not None and method == "POST" \
                and path.endswith("/checkpoints") and status == 201:
            job_id = path.split("/")[2]
            job = store.get_job(job_id)
            if job is not None:
                cache_job_summary(cache, job, payload["done"])
        return status, payload

    return dispatch


def make_handler(dispatch, health_fn=None):
    """BaseHTTPRequestHandler subclass bound to injected callbacks."""

    class ServiceHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send(self, status, payload):
            data = json.dumps(payload, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _dispatch(self, method):
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError:
                self._send(400, {"error": "invalid json body"})
                return
            try:
                if method == "GET" and path == "/health" \
                        and health_fn is not None:
                    status, payload = health_fn()
                else:
                    status, payload = dispatch(method, path, body)
            except Exception as exc:
                status, payload = 500, {"error": type(exc).__name__}
            self._send(status, payload)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def log_message(self, format, *args):
            pass

    return ServiceHandler


def make_server(host, port, dispatch, health_fn=None):
    """Bind a ThreadingHTTPServer. Port 0 picks an ephemeral port."""
    server = ThreadingHTTPServer((host, int(port)),
                                 make_handler(dispatch, health_fn))
    server.daemon_threads = True
    return server


def health_payload(store, pg_probe, cache_probe):
    """Compose the /health body from live dependency probes."""
    pg = pg_probe()
    cache = cache_probe()
    counts = store.counts()
    ok = (not pg["configured"] or pg["ok"]) and \
        (not cache["configured"] or cache["ok"])
    return (200 if ok else 503), {
        "status": "ok" if ok else "degraded",
        "postgres": pg,
        "redis": cache,
        "jobs": counts["jobs"],
        "checkpoints": counts["checkpoints"],
    }


def probe_http(base_url, path="/health", body=None, timeout=5):
    """One real HTTP round trip through urllib, returning the reply."""
    url = str(base_url).rstrip("/") + path
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url, data=data, headers=headers,
        method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(
                response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))
