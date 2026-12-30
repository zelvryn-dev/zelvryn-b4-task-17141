"""CLI entry: pipeline summary by default, HTTP service on serve.

Usage:
  python3 -m streamforge [seed]   print the pipeline JSON summary
  python3 -m streamforge serve    bind the TCP HTTP service

The serve path wires the real stores from the environment: Postgres
through pg8000 when PGHOST is set, Redis through redis-py when
REDIS_HOST is set, and the pipeline callback is late bound so the
installed core implementation answers POST /pipeline.
"""
import json
import os
import sys
import time

from .cache_store import cache_health, open_cache
from .core import run_pipeline
from .http_service import build_dispatch, health_payload, make_server
from .pg_store import open_store, postgres_health


def _pipeline(seed):
    from .core import run_pipeline as installed_pipeline

    return installed_pipeline(seed)


def serve(env=None):
    env = dict(os.environ if env is None else env)
    store = open_store(env)
    cache = open_cache(env)
    dispatch = build_dispatch(store, cache, pipeline_fn=_pipeline)
    server = make_server(
        env.get("API_HOST") or "0.0.0.0",
        int(env.get("API_PORT") or 8080),
        dispatch,
        health_fn=lambda: health_payload(
            store, lambda: postgres_health(env),
            lambda: cache_health(env)))
    print("streamforge api listening on %s:%d"
          % (server.server_address[0], server.server_address[1]),
          flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        try:
            cache.close()
        finally:
            store.close()
    return 0


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] == "serve":
        return serve()
    seed = int(args[0]) if args else 17141
    started = time.perf_counter()
    result = run_pipeline(seed)
    result["elapsed_s"] = round(time.perf_counter() - started, 6)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
