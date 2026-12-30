"""StreamForge facade: public API wiring over the service modules.

Bottleneck profile first: sample analysis is the hot path, bounded to
O(chunk_size) memory with a 4 MiB traced cap at 1,000,000 samples and
a 300,000 sample throughput floor far inside 10 seconds. Planning
stages are O(rungs) and O(count). Every synthetic input derives from
an explicit integer seed, so pipeline output, manifest checksums and
reprocessing state are deterministic across runs. This module only
wires stages together; the contracts live in the service modules:
probe_parser (ingest), segment_packager (normalize and HLS),
subtitle_track (drift and keyframes), abr_ladder (renditions),
job_store (migration, resume, persistence), transcode_dag,
quota_scheduler, webhook_notifier and http_control_api.
"""
import os
import threading

from .abr_ladder import plan_bitrate_ladder, plan_contact_sheet
from .cache_store import cache_health, open_cache
from .config import load_settings
from .http_control_api import handle_request
from .http_service import (build_dispatch, health_payload, make_server,
                           probe_http)
from .job_store import migrate_manifest, reprocess
from .media_models import regression_guard
from .pg_store import open_store, postgres_health
from .sql_schema import migration_names, schema_tables
from .probe_parser import analyze_stream, parse_probe, synthetic_samples
from .quota_scheduler import QuotaScheduler, plan_upload_resume
from .seed_data import (seed_captions, seed_frames, seed_manifest_v2,
                        seed_probe_payload, seed_segments)
from .segment_packager import (normalize_segments, render_master_playlist,
                               render_media_playlist)
from .subtitle_track import (build_keyframe_index, correct_caption_drift,
                             render_webvtt)
from .transcode_dag import build_transcode_dag, watermark_filter
from .webhook_notifier import DeliveryLog, build_payload, sign_payload

__all__ = [
    "analyze_stream", "build_keyframe_index", "correct_caption_drift",
    "migrate_manifest", "normalize_segments", "plan_bitrate_ladder",
    "plan_contact_sheet", "regression_guard", "reprocess",
    "run_pipeline", "synthetic_samples",
]


def run_pipeline(seed=17141):
    """Run every milestone stage over seeded data, deterministically.

    Returns the summary dict the CLI prints: loudness stats, segment
    normalization, corrected captions, keyframes, ladder, contact
    sheet, migrated manifest, two reprocess passes, the regression
    guard verdict, plus the service extras (probe summary, playlists,
    WebVTT, transcode graph, quota snapshot, upload resume plan, job
    store counts and the signed webhook payload).
    """
    settings = load_settings({})
    stats = analyze_stream(
        synthetic_samples(seed, 48000),
        chunk_size=settings["chunk_size"],
        sample_rate=settings["sample_rate"])
    probe = parse_probe(seed_probe_payload())
    segments = normalize_segments(seed_segments())
    raw_captions, anchors = seed_captions()
    captions = correct_caption_drift(raw_captions, anchors)
    keyframes = build_keyframe_index(
        seed_frames(), max_interval_ms=settings["max_interval_ms"],
        scene_threshold=settings["scene_threshold"])
    ladder = plan_bitrate_ladder(1920, 1080, 8000, budget_kbps=6000)
    contact_sheet = plan_contact_sheet(9000, 9)
    manifest = migrate_manifest(
        seed_manifest_v2(captions, ladder, keyframes))
    first = reprocess(manifest)
    second = reprocess(manifest, first["state"])
    guard = regression_guard(
        {"rms": 0.5, "peak": 0.8},
        {"rms": stats["rms"], "peak": stats["peak"]},
        {"rms": 0.5, "peak": 0.5})

    dag = build_transcode_dag(ladder, len(segments["segments"]),
                              watermark_text="streamforge")
    scheduler = QuotaScheduler({"seed-tenant": 1},
                               default_quota=settings["default_quota"])
    scheduler.submit("job-seed-17141", "seed-tenant")
    scheduler.submit("job-seed-17142", "seed-tenant")
    promoted = scheduler.complete("job-seed-17141")
    upload = plan_upload_resume(1048576, 262144, [0, 1, 3])

    env = dict(os.environ)
    store = open_store(env)
    cache = open_cache(env)
    server = None
    try:
        if store.get_job("job-seed-17141") is None:
            status, created = handle_request(
                "POST", "/jobs",
                {"id": "job-seed-17141", "tenant": "seed-tenant",
                 "title": manifest["title"], "manifest": manifest}, store)
        else:
            status = 201
        for result in first["results"]:
            store.record_checkpoint("job-seed-17141", result["id"],
                                    result["checksum"])
        health_status, health = handle_request("GET", "/health", {}, store)
        store_counts = store.counts()
        done = store.done_set("job-seed-17141")
        dispatch = build_dispatch(store, cache, pipeline_fn=run_pipeline)
        server = make_server(
            "127.0.0.1", 0, dispatch,
            health_fn=lambda: health_payload(
                store, lambda: postgres_health(env),
                lambda: cache_health(env)))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = "http://127.0.0.1:%d" % server.server_address[1]
            http_health_status, http_health = probe_http(base, "/health")
            http_job_status, http_job = probe_http(
                base, "/jobs/job-seed-17141")
        finally:
            server.shutdown()
            thread.join(timeout=5)
    finally:
        if server is not None:
            server.server_close()
        try:
            cache.close()
        finally:
            store.close()

    payload = build_payload(
        "job.packaged", "job-seed-17141", "seed-tenant",
        detail={"checksum": manifest["checksum"],
                "segments": len(manifest["segments"])},
        logical_ts=int(seed))
    signature = sign_payload(payload, "seed-%d" % int(seed))
    log = DeliveryLog()
    log.record(payload, signature, 200)

    video_segments = [s for s in segments["segments"]
                      if s["kind"] == "video"]
    return {
        "seed": int(seed),
        "stats": stats,
        "probe": probe,
        "segments": segments,
        "captions": captions,
        "keyframes": keyframes,
        "ladder": ladder,
        "contact_sheet": contact_sheet,
        "manifest": manifest,
        "reprocess_first": first,
        "reprocess_second": second,
        "guard": guard,
        "playlists": {
            "master": render_master_playlist(ladder),
            "media": render_media_playlist(video_segments),
        },
        "webvtt": render_webvtt(captions),
        "watermark": watermark_filter("streamforge"),
        "dag": dag.to_dict(),
        "quota": {"promoted": promoted, "snapshot": scheduler.snapshot()},
        "upload_resume": upload,
        "control_api": {"create_status": status,
                        "health_status": health_status, "health": health},
        "job_store": {"counts": store_counts, "done": done},
        "schema": {"tables": schema_tables(),
                   "migrations": migration_names()},
        "http_service": {"health_status": http_health_status,
                         "health": http_health,
                         "job_status": http_job_status,
                         "job_done": http_job.get("job", {}).get("done", http_job)},
        "webhook": {"payload": payload, "signature": signature,
                    "delivery": log.summary()},
    }
