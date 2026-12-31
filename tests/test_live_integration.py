"""Live integration checks against real Postgres, Redis and HTTP.

These run whenever REQUIRE_LIVE_INFRA=1 or PGHOST is present, which
is always true inside the compose verify service. They talk to the
infrastructure directly with the native pg8000 and redis clients
plus urllib, independent of the application modules, so a paper
implementation cannot pass: rows must land in Postgres, keys with
TTLs must exist in Redis with command counters growing, and the API
must answer over real TCP.
"""
import json
import os
import pathlib
import sys
import unittest
import urllib.request
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]
                       / "workspace"))

LIVE = os.environ.get("REQUIRE_LIVE_INFRA") == "1" or bool(
    os.environ.get("PGHOST"))


def http_json(method, url, body=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(
                response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


@unittest.skipUnless(LIVE, "live infrastructure not configured")
class LiveIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pg8000.dbapi
        import redis

        cls.pg = pg8000.dbapi.connect(
            host=os.environ["PGHOST"],
            port=int(os.environ.get("PGPORT") or 5432),
            database=os.environ.get("PGDATABASE") or "streamforge",
            user=os.environ.get("PGUSER") or "streamforge",
            password=os.environ.get("PGPASSWORD") or None,
            timeout=5)
        cls.redis = redis.Redis(
            host=os.environ["REDIS_HOST"],
            port=int(os.environ.get("REDIS_PORT") or 6379),
            decode_responses=True,
            socket_connect_timeout=5, socket_timeout=5)
        cls.api = (os.environ.get("API_BASE_URL")
                   or "http://api:8080").rstrip("/")
        cls.job_id = "job-live-" + uuid.uuid4().hex[:12]

    @classmethod
    def tearDownClass(cls):
        try:
            cls.redis.close()
        finally:
            cls.pg.close()

    def pg_one(self, sql, params=()):
        cursor = self.pg.cursor()
        try:
            cursor.execute(sql, params)
            return cursor.fetchone()
        finally:
            cursor.close()

    def test_postgres_schema_and_seed_rows(self):
        row = self.pg_one("SELECT 1")
        self.assertEqual(int(row[0]), 1)
        cursor = self.pg.cursor()
        try:
            cursor.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name")
            tables = [r[0] for r in cursor.fetchall()]
        finally:
            cursor.close()
        for table in ("captions", "checkpoints", "jobs", "segments"):
            self.assertIn(table, tables)
        seed = self.pg_one(
            "SELECT COUNT(*) FROM segments WHERE job_id = %s",
            ("job-seed-17141",))
        self.assertGreaterEqual(int(seed[0]), 2)

    def test_http_health_probes_dependencies(self):
        status, payload = http_json("GET", self.api + "/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["postgres"]["configured"])
        self.assertTrue(payload["postgres"]["ok"])
        self.assertTrue(payload["redis"]["configured"])
        self.assertTrue(payload["redis"]["ok"])

    def test_http_job_round_trip_lands_in_postgres_and_redis(self):
        before = int(self.redis.info("stats")["total_commands_processed"])
        status, payload = http_json("POST", self.api + "/jobs", {
            "id": self.job_id, "tenant": "live-tenant",
            "title": "live integration job",
            "manifest": {"version": 3, "segments": []}})
        self.assertEqual(status, 201)
        self.assertEqual(payload["job"]["id"], self.job_id)
        self.assertEqual(payload["cached"]["id"], self.job_id)

        status, payload = http_json(
            "POST", self.api + "/jobs/" + self.job_id + "/checkpoints",
            {"segment_id": "v1", "checksum": "live-sum-1"})
        self.assertEqual(status, 201)
        self.assertEqual(payload["done"], ["v1"])

        status, payload = http_json(
            "GET", self.api + "/jobs/" + self.job_id)
        self.assertEqual(status, 200)
        self.assertEqual(payload["job"]["done"], ["v1"])

        row = self.pg_one(
            "SELECT tenant, title, state FROM jobs WHERE id = %s",
            (self.job_id,))
        self.assertEqual(row[0], "live-tenant")
        self.assertEqual(row[1], "live integration job")
        done = self.pg_one(
            "SELECT COUNT(*) FROM checkpoints WHERE job_id = %s",
            (self.job_id,))
        self.assertEqual(int(done[0]), 1)

        key = "streamforge:job:" + self.job_id
        cached = self.redis.get(key)
        self.assertIsNotNone(cached)
        self.assertEqual(json.loads(cached)["done"], ["v1"])
        ttl = self.redis.ttl(key)
        self.assertGreater(ttl, 0)
        self.assertLessEqual(ttl, 300)
        self.assertEqual(
            self.redis.smembers("streamforge:done:" + self.job_id),
            {"v1"})
        self.assertTrue(self.redis.ping())
        after = int(self.redis.info("stats")["total_commands_processed"])
        self.assertGreater(after, before)

    def test_http_pipeline_uses_installed_core(self):
        status, payload = http_json("POST", self.api + "/pipeline",
                                    {"seed": 17141})
        self.assertEqual(status, 200)
        self.assertEqual(payload["seed"], 17141)
        self.assertEqual(payload["stats"]["count"], 48000)
        self.assertLessEqual(payload["stats"]["peak"], 0.8)
        self.assertGreater(payload["stats"]["rms"], 0.0)
        self.assertLessEqual(payload["stats"]["rms"],
                             payload["stats"]["peak"])
        self.assertTrue(payload["guard_passed"])
        self.assertEqual(len(payload["manifest_checksum"]), 64)


if __name__ == "__main__":
    unittest.main()
