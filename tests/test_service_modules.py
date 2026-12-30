import pathlib
import sys
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

from streamforge.cache_store import (MemoryCache, cache_health,
                                     cache_job_summary, open_cache)
from streamforge.http_service import (build_dispatch, health_payload,
                                      make_server, probe_http)
from streamforge.pg_store import open_store, pg_settings, postgres_health
from streamforge.abr_ladder import estimate_bandwidth_kbps, rendition_name
from streamforge.config import load_settings
from streamforge.http_control_api import handle_request
from streamforge.job_store import JobStore
from streamforge.media_models import Segment, canonical_json, sha256_hex
from streamforge.probe_parser import loudness_windows, parse_probe
from streamforge.quota_scheduler import (QuotaScheduler, TokenBucket,
                                         plan_upload_resume)
from streamforge.segment_packager import (render_master_playlist,
                                          render_media_playlist)
from streamforge.sql_schema import (POSTGRES_DDL, SEED_ROWS, SQLITE_DDL,
                                    schema_tables)
from streamforge.subtitle_track import parse_webvtt, render_webvtt
from streamforge.transcode_dag import Task, TranscodeDag, build_transcode_dag
from streamforge.webhook_notifier import (backoff_ms, build_payload,
                                          sign_payload, verify_signature)


class DagTests(unittest.TestCase):
    def test_topo_order_respects_dependencies(self):
        dag = build_transcode_dag(
            [{"width": 1280, "height": 720, "bitrate_kbps": 3000}], 4,
            watermark_text="mark")
        order = dag.topo_order()
        self.assertLess(order.index("probe"), order.index("segments"))
        self.assertLess(order.index("segments"),
                        order.index("rendition-720p"))
        self.assertLess(order.index("package"), order.index("notify"))
        self.assertGreater(dag.critical_path_ms(), 0)

    def test_cycle_rejected(self):
        dag = TranscodeDag()
        dag.add(Task("a", "x", depends_on=["b"]))
        dag.add(Task("b", "x", depends_on=["a"]))
        with self.assertRaises(ValueError):
            dag.topo_order()

    def test_unknown_dependency_rejected(self):
        dag = TranscodeDag()
        dag.add(Task("a", "x", depends_on=["missing"]))
        with self.assertRaises(ValueError):
            dag.topo_order()


class QuotaTests(unittest.TestCase):
    def test_tenant_cap_and_promotion(self):
        scheduler = QuotaScheduler({"acme": 1}, default_quota=2)
        self.assertEqual(scheduler.submit("j1", "acme"), "running")
        self.assertEqual(scheduler.submit("j2", "acme"), "waiting")
        self.assertEqual(scheduler.submit("j3", "other"), "running")
        self.assertEqual(scheduler.complete("j1"), ["j2"])
        snap = scheduler.snapshot()
        self.assertEqual(snap["waiting"], [])
        self.assertEqual(snap["running"]["acme"], ["j2"])

    def test_token_bucket_refills(self):
        bucket = TokenBucket(capacity=2, refill_per_s=1.0)
        self.assertTrue(bucket.allow(0.0))
        self.assertTrue(bucket.allow(0.0))
        self.assertFalse(bucket.allow(0.0))
        self.assertTrue(bucket.allow(1.5))

    def test_upload_resume_plan(self):
        plan = plan_upload_resume(1000, 256, [0, 2])
        self.assertEqual(plan["chunk_count"], 4)
        self.assertEqual(plan["missing"], [1, 3])
        self.assertEqual(plan["resume_offset"], 256)
        self.assertFalse(plan["complete"])
        done = plan_upload_resume(512, 256, [0, 1])
        self.assertTrue(done["complete"])
        self.assertEqual(done["resume_offset"], 512)


class WebhookTests(unittest.TestCase):
    def test_sign_and_verify(self):
        body = build_payload("job.packaged", "j1", "acme",
                             detail={"segments": 2}, logical_ts=7)
        signature = sign_payload(body, "unit-test-key")
        self.assertEqual(len(signature), 64)
        self.assertTrue(verify_signature(body, "unit-test-key", signature))
        self.assertFalse(verify_signature(body, "other-key", signature))

    def test_payload_event_id_deterministic(self):
        a = build_payload("job.queued", "j1", "acme")
        b = build_payload("job.queued", "j1", "acme")
        self.assertEqual(a["event_id"], b["event_id"])

    def test_backoff_grows_and_caps(self):
        self.assertEqual(backoff_ms(0), 500)
        self.assertEqual(backoff_ms(2), 2000)
        self.assertEqual(backoff_ms(30), 60000)


class HttpApiTests(unittest.TestCase):
    def setUp(self):
        self.store = JobStore()

    def tearDown(self):
        self.store.close()

    def test_health_and_job_lifecycle(self):
        status, payload = handle_request("GET", "/health", {}, self.store)
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        status, payload = handle_request(
            "POST", "/jobs",
            {"id": "j1", "tenant": "acme", "title": "demo"}, self.store)
        self.assertEqual(status, 201)
        status, _payload = handle_request(
            "POST", "/jobs",
            {"id": "j1", "tenant": "acme", "title": "demo"}, self.store)
        self.assertEqual(status, 409)
        status, payload = handle_request(
            "POST", "/jobs/j1/checkpoints",
            {"segment_id": "v1", "checksum": "abc"}, self.store)
        self.assertEqual(status, 201)
        self.assertEqual(payload["done"], ["v1"])
        status, payload = handle_request("GET", "/jobs/j1", {}, self.store)
        self.assertEqual(payload["job"]["done"], ["v1"])

    def test_missing_job_and_route(self):
        status, _payload = handle_request("GET", "/jobs/nope", {}, self.store)
        self.assertEqual(status, 404)
        status, _payload = handle_request("GET", "/unknown", {}, self.store)
        self.assertEqual(status, 404)
        status, _payload = handle_request(
            "POST", "/jobs", {"id": "j2"}, self.store)
        self.assertEqual(status, 400)


class JobStoreTests(unittest.TestCase):
    def test_crud_and_checkpoints(self):
        store = JobStore()
        try:
            store.create_job("j1", "acme", "demo", {"version": 3})
            self.assertEqual(store.get_job("j1")["state"], "queued")
            self.assertTrue(store.set_state("j1", "running"))
            store.record_checkpoint("j1", "v2", "sum2")
            store.record_checkpoint("j1", "v1", "sum1")
            self.assertEqual(store.done_set("j1"), ["v1", "v2"])
            self.assertEqual(store.counts(), {"jobs": 1, "checkpoints": 2})
            self.assertEqual([j["id"] for j in store.list_jobs("acme")],
                             ["j1"])
            self.assertIsNone(store.get_job("missing"))
        finally:
            store.close()


class SchemaTests(unittest.TestCase):
    def test_ddl_covers_tables(self):
        for table in schema_tables():
            self.assertIn("CREATE TABLE IF NOT EXISTS " + table,
                          POSTGRES_DDL)
            self.assertIn("CREATE TABLE IF NOT EXISTS " + table, SQLITE_DDL)
        self.assertIn("JSONB", POSTGRES_DDL)
        self.assertTrue(SEED_ROWS)


class ProbeAndPlaylistTests(unittest.TestCase):
    def test_parse_probe(self):
        summary = parse_probe({
            "format": {"duration": "9.5", "format_name": "mov,mp4",
                       "size": "1000", "bit_rate": "6000000"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264",
                 "width": 1920, "height": 1080, "avg_frame_rate": "30000/1001"},
                {"codec_type": "audio", "codec_name": "aac",
                 "sample_rate": "48000", "channels": 2}]})
        self.assertEqual(summary["duration_ms"], 9500)
        self.assertEqual(summary["width"], 1920)
        self.assertAlmostEqual(summary["avg_frame_rate"], 29.97, places=2)
        self.assertEqual(summary["sample_rate"], 48000)

    def test_loudness_windows(self):
        windows = loudness_windows([0.5, -0.5, 1.0, -1.0], window=2)
        self.assertEqual(len(windows), 2)
        self.assertAlmostEqual(windows[0]["rms"], 0.5)
        self.assertAlmostEqual(windows[1]["peak"], 1.0)

    def test_playlists(self):
        ladder = [{"width": 1920, "height": 1080, "bitrate_kbps": 6000},
                  {"width": 1280, "height": 720, "bitrate_kbps": 3000}]
        master = render_master_playlist(ladder)
        self.assertIn("BANDWIDTH=6128000", master)
        self.assertIn("variant-720p.m3u8", master)
        self.assertEqual(estimate_bandwidth_kbps(ladder), 6128)
        self.assertEqual(rendition_name(ladder[0]), "1080p-6000k")
        media = render_media_playlist([
            {"id": "v1", "start_ms": 0, "end_ms": 4000, "kind": "video",
             "bitrate_kbps": 6000}])
        self.assertIn("#EXTINF:4.000,", media)
        self.assertIn("#EXT-X-ENDLIST", media)

    def test_webvtt_round_trip(self):
        captions = [{"id": "c1", "start_ms": 1000, "end_ms": 2000,
                     "text": "one"},
                    {"id": "c2", "start_ms": 65000, "end_ms": 66000,
                     "text": "two"}]
        parsed = parse_webvtt(render_webvtt(captions))
        self.assertEqual(parsed, captions)


class ModelAndConfigTests(unittest.TestCase):
    def test_segment_model_and_canonical_digest(self):
        seg = Segment.from_dict({"id": "v1", "start_ms": 0, "end_ms": 4000,
                                 "kind": "video", "bitrate_kbps": 6000})
        self.assertEqual(seg.duration_ms, 4000)
        with self.assertRaises(ValueError):
            Segment.from_dict({"id": "x", "start_ms": 5, "end_ms": 5,
                               "kind": "video", "bitrate_kbps": 1})
        self.assertEqual(canonical_json({"b": 1, "a": 2}), '{"a":2,"b":1}')
        self.assertEqual(sha256_hex({"a": 2, "b": 1}),
                         sha256_hex({"b": 1, "a": 2}))

    def test_settings_defaults_and_overrides(self):
        settings = load_settings({})
        self.assertEqual(settings["sample_rate"], 48000)
        settings = load_settings({"STREAMFORGE_CHUNK_SIZE": "1024",
                                  "DATABASE_URL": "postgres://db/streamforge"})
        self.assertEqual(settings["chunk_size"], 1024)
        self.assertTrue(settings["database_url"].startswith("postgres://"))
        with self.assertRaises(ValueError):
            load_settings({"STREAMFORGE_CHUNK_SIZE": "0"})

class CacheAndHttpServiceTests(unittest.TestCase):
    def test_memory_cache_ttl_and_sets(self):
        now = [100.0]
        cache = MemoryCache(clock=lambda: now[0])
        try:
            self.assertTrue(cache.ping())
            cache.setex("k", 10, "v")
            self.assertEqual(cache.get("k"), "v")
            self.assertEqual(cache.ttl("k"), 10)
            now[0] = 111.0
            self.assertIsNone(cache.get("k"))
            self.assertEqual(cache.sadd("done", "v2", "v1"), 2)
            self.assertEqual(cache.smembers("done"), ["v1", "v2"])
            self.assertEqual(cache.delete("done"), 1)
        finally:
            cache.close()

    def test_cache_job_summary_readback(self):
        cache = open_cache({})
        try:
            job = {"id": "j9", "tenant": "acme", "title": "demo",
                   "state": "queued"}
            summary = cache_job_summary(cache, job, ["v1"])
            self.assertEqual(summary["done"], ["v1"])
            self.assertEqual(cache.smembers("streamforge:done:j9"),
                             ["v1"])
        finally:
            cache.close()

    def test_unconfigured_health_probes(self):
        self.assertEqual(postgres_health({}),
                         {"configured": False, "ok": False})
        self.assertEqual(cache_health({}),
                         {"configured": False, "ok": False})
        settings = pg_settings({"PGHOST": "db", "PGPORT": "5433"})
        self.assertEqual(settings["host"], "db")
        self.assertEqual(settings["port"], 5433)
        self.assertEqual(pg_settings({})["port"], 5432)

    def test_real_http_round_trip_over_tcp(self):
        store = open_store({})
        cache = open_cache({})
        dispatch = build_dispatch(
            store, cache,
            pipeline_fn=lambda seed: {
                "seed": seed, "stats": {"count": 3},
                "manifest": {"checksum": "x" * 64, "segments": [1]},
                "guard": {"passed": True}})
        server = make_server(
            "127.0.0.1", 0, dispatch,
            health_fn=lambda: health_payload(
                store, lambda: postgres_health({}),
                lambda: cache_health({})))
        thread = threading.Thread(target=server.serve_forever,
                                  daemon=True)
        thread.start()
        try:
            base = "http://127.0.0.1:%d" % server.server_address[1]
            status, payload = probe_http(base, "/health")
            self.assertEqual(status, 200)
            self.assertEqual(payload["status"], "ok")
            status, payload = probe_http(base, "/jobs", {
                "id": "j-http", "tenant": "acme", "title": "demo"})
            self.assertEqual(status, 201)
            self.assertEqual(payload["cached"]["id"], "j-http")
            status, payload = probe_http(base, "/pipeline",
                                         {"seed": 17141})
            self.assertEqual(status, 200)
            self.assertEqual(payload["stats"]["count"], 3)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            try:
                cache.close()
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
