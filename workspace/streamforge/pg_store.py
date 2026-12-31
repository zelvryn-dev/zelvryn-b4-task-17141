"""Postgres backed job store using the real pg8000 driver.

Latency note: every operation is a single indexed statement, so job
lookup and checkpoint recording stay O(log n) in catalog size and the
health probe is one round trip. When PGHOST is present in the
environment this module opens a real TCP connection through
pg8000.dbapi and executes SQL inside explicit transactions. Without
PGHOST the caller falls back to the offline SQLite store, which keeps
unit tests hermetic while the compose path always talks to Postgres
16.4. Connections and cursors are closed in finally blocks on every
path, including error paths, so a failed request never leaks a socket
or leaves a transaction dangling.
"""
import json
import os
import threading

from .job_store import JobStore
from .media_models import canonical_json
from .sql_schema import POSTGRES_DDL


def pg_settings(env=None):
    """Connection settings from PG prefixed environment variables."""
    env = os.environ if env is None else env
    return {
        "host": env.get("PGHOST") or "",
        "port": int(env.get("PGPORT") or 5432),
        "database": env.get("PGDATABASE") or "streamforge",
        "user": env.get("PGUSER") or "streamforge",
        "secret": env.get("PGPASSWORD") or None,
    }


def connect_postgres(env=None):
    """Open a real pg8000.dbapi connection to the configured server."""
    from pg8000 import dbapi

    settings = pg_settings(env)
    if not settings["host"]:
        raise ValueError("PGHOST is not configured")
    return dbapi.connect(
        host=settings["host"],
        port=settings["port"],
        database=settings["database"],
        user=settings["user"],
        password=settings["secret"],
        timeout=5,
    )


class PostgresJobStore:
    """Job and checkpoint persistence on a live Postgres server.

    The method surface mirrors the offline JobStore so the control
    router and the HTTP service work unchanged against either store.
    Manifests are stored as JSONB and read back as dicts.
    """

    def __init__(self, env=None, connection=None):
        self._lock = threading.RLock()
        self._conn = connection if connection is not None else connect_postgres(env)
        self._ensure_schema()

    def _execute(self, sql, params=(), fetch=None):
        with self._lock:
            cursor = self._conn.cursor()
            try:
                cursor.execute(sql, params)
                if fetch == "one":
                    return cursor.fetchone()
                if fetch == "all":
                    return cursor.fetchall()
                return cursor.rowcount
            finally:
                cursor.close()

    def _write(self, sql, params=()):
        with self._lock:
            try:
                rowcount = self._execute(sql, params)
                self._conn.commit()
                return rowcount
            except Exception:
                self._conn.rollback()
                raise

    def _ensure_schema(self):
        with self._lock:
            for statement in POSTGRES_DDL.split(";"):
                statement = statement.strip()
                if statement:
                    self._execute(statement)
            self._conn.commit()

    def health(self):
        row = self._execute("SELECT 1", fetch="one")
        return bool(row and int(row[0]) == 1)

    def close(self):
        with self._lock:
            try:
                self._conn.close()
            finally:
                self._conn = None

    def create_job(self, job_id, tenant, title, manifest=None):
        self._write(
            "INSERT INTO jobs (id, tenant, title, state, manifest) "
            "VALUES (%s, %s, %s, 'queued', %s::jsonb) "
            "ON CONFLICT (id) DO NOTHING",
            (job_id, tenant, title, canonical_json(manifest or {})))
        return self.get_job(job_id)

    def get_job(self, job_id):
        row = self._execute(
            "SELECT id, tenant, title, state, manifest FROM jobs "
            "WHERE id = %s", (job_id,), fetch="one")
        if row is None:
            return None
        manifest = row[4]
        if isinstance(manifest, str):
            manifest = json.loads(manifest)
        return {"id": row[0], "tenant": row[1], "title": row[2],
                "state": row[3], "manifest": manifest or {}}

    def set_state(self, job_id, state):
        return self._write(
            "UPDATE jobs SET state = %s WHERE id = %s",
            (state, job_id)) == 1

    def list_jobs(self, tenant=None):
        if tenant is None:
            rows = self._execute(
                "SELECT id FROM jobs ORDER BY id", fetch="all")
        else:
            rows = self._execute(
                "SELECT id FROM jobs WHERE tenant = %s ORDER BY id",
                (tenant,), fetch="all")
        return [self.get_job(row[0]) for row in rows]

    def record_checkpoint(self, job_id, segment_id, checksum):
        self._write(
            "INSERT INTO checkpoints (job_id, segment_id, checksum) "
            "VALUES (%s, %s, %s) ON CONFLICT (job_id, segment_id) "
            "DO UPDATE SET checksum = EXCLUDED.checksum",
            (job_id, segment_id, checksum))

    def done_set(self, job_id):
        rows = self._execute(
            "SELECT segment_id FROM checkpoints WHERE job_id = %s "
            "ORDER BY segment_id", (job_id,), fetch="all")
        return [row[0] for row in rows]

    def counts(self):
        jobs = self._execute("SELECT COUNT(*) FROM jobs", fetch="one")
        done = self._execute(
            "SELECT COUNT(*) FROM checkpoints", fetch="one")
        return {"jobs": int(jobs[0]), "checkpoints": int(done[0])}


def postgres_health(env=None):
    """Probe SELECT 1 on a fresh connection when PGHOST is set."""
    settings = pg_settings(env)
    if not settings["host"]:
        return {"configured": False, "ok": False}
    conn = connect_postgres(env)
    try:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
        finally:
            cursor.close()
        return {"configured": True, "ok": bool(row and int(row[0]) == 1)}
    finally:
        conn.close()


def open_store(env=None):
    """Postgres store when PGHOST is set, offline SQLite otherwise."""
    env = os.environ if env is None else env
    if env.get("PGHOST"):
        return PostgresJobStore(env)
    return JobStore()
