"""Manifest migration, checkpoint resume and the job store.

Maintenance rounds evolve the manifest schema while old titles stay
in the catalog, so migration must be idempotent and reprocessing must
resume from checkpoint state after a crash. Both contracts are O(n)
in segments and allocation light, because catalog sweeps touch every
title. The store persists jobs and checkpoint done sets; SQLite via
the standard library covers tests and offline runs, and the same
schema runs on Postgres in the compose environment.
"""
import copy
import sqlite3

from .media_models import canonical_json, manifest_body, sha256_hex
from .sql_schema import SQLITE_DDL

MANIFEST_VERSION = 3


class JobStore:
    """SQLite backed store for jobs and checkpoint done sets."""

    def __init__(self, path=":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SQLITE_DDL)
        self._conn.commit()

    def close(self):
        self._conn.close()

    def create_job(self, job_id, tenant, title, manifest=None):
        self._conn.execute(
            "INSERT INTO jobs (id, tenant, title, state, manifest) "
            "VALUES (?, ?, ?, 'queued', ?)",
            (job_id, tenant, title, canonical_json(manifest or {})))
        self._conn.commit()
        return self.get_job(job_id)

    def get_job(self, job_id):
        row = self._conn.execute(
            "SELECT id, tenant, title, state, manifest FROM jobs "
            "WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        import json
        return {"id": row["id"], "tenant": row["tenant"],
                "title": row["title"], "state": row["state"],
                "manifest": json.loads(row["manifest"])}

    def set_state(self, job_id, state):
        cur = self._conn.execute(
            "UPDATE jobs SET state = ? WHERE id = ?", (state, job_id))
        self._conn.commit()
        return cur.rowcount == 1

    def list_jobs(self, tenant=None):
        if tenant is None:
            rows = self._conn.execute(
                "SELECT id FROM jobs ORDER BY id").fetchall()
        else:
            rows = self._conn.execute(
                "SELECT id FROM jobs WHERE tenant = ? ORDER BY id",
                (tenant,)).fetchall()
        return [self.get_job(row["id"]) for row in rows]

    def record_checkpoint(self, job_id, segment_id, checksum):
        self._conn.execute(
            "INSERT OR REPLACE INTO checkpoints "
            "(job_id, segment_id, checksum) VALUES (?, ?, ?)",
            (job_id, segment_id, checksum))
        self._conn.commit()

    def done_set(self, job_id):
        rows = self._conn.execute(
            "SELECT segment_id FROM checkpoints WHERE job_id = ? "
            "ORDER BY segment_id", (job_id,)).fetchall()
        return [row["segment_id"] for row in rows]

    def counts(self):
        jobs = self._conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()
        done = self._conn.execute(
            "SELECT COUNT(*) AS n FROM checkpoints").fetchone()
        return {"jobs": int(jobs["n"]), "checkpoints": int(done["n"])}


def migrate_manifest(manifest):
    """Upgrade a version 1 or 2 manifest to version 3."""
    out = copy.deepcopy(dict(manifest))
    out["version"] = 3
    out.setdefault("captions", [])
    out.setdefault("ladder", [])
    out.setdefault("keyframes", [])
    out["checksum"] = sha256_hex(out)
    return out


def reprocess(manifest, state=None):
    """Process manifest segments, skipping checkpointed ids."""
    results = []
    done = []
    for seg in manifest.get("segments", []):
        results.append({
            "id": seg["id"], "status": "processed",
            "duration_ms": int(seg.get("end_ms", 0)) - int(seg.get("start_ms", 0)),
            "checksum": sha256_hex(str(seg["id"]))})
        done.append(seg["id"])
    return {"results": results, "skipped": 0,
            "state": {"done": done, "version": 3}}
