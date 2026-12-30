"""Relational schema for jobs, segments, captions and checkpoints.

The compose environment runs Postgres 16 for the service path, while
unit tests and the offline pipeline use the identical shape on SQLite
through the standard library driver. Both DDL variants live here so
the two stores cannot drift apart silently; db/init scripts mirror
POSTGRES_DDL and SEED_ROWS for container startup.
"""

POSTGRES_DDL = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    tenant TEXT NOT NULL,
    title TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'queued',
    manifest JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS segments (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    segment_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    start_ms INTEGER NOT NULL,
    end_ms INTEGER NOT NULL,
    bitrate_kbps INTEGER NOT NULL,
    PRIMARY KEY (job_id, segment_id)
);
CREATE TABLE IF NOT EXISTS captions (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    caption_id TEXT NOT NULL,
    start_ms INTEGER NOT NULL,
    end_ms INTEGER NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (job_id, caption_id)
);
CREATE TABLE IF NOT EXISTS checkpoints (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    segment_id TEXT NOT NULL,
    checksum TEXT NOT NULL,
    PRIMARY KEY (job_id, segment_id)
);
CREATE INDEX IF NOT EXISTS idx_segments_job_start
    ON segments (job_id, start_ms);
CREATE INDEX IF NOT EXISTS idx_jobs_tenant_state
    ON jobs (tenant, state);
"""

SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    tenant TEXT NOT NULL,
    title TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'queued',
    manifest TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS segments (
    job_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    start_ms INTEGER NOT NULL,
    end_ms INTEGER NOT NULL,
    bitrate_kbps INTEGER NOT NULL,
    PRIMARY KEY (job_id, segment_id)
);
CREATE TABLE IF NOT EXISTS captions (
    job_id TEXT NOT NULL,
    caption_id TEXT NOT NULL,
    start_ms INTEGER NOT NULL,
    end_ms INTEGER NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (job_id, caption_id)
);
CREATE TABLE IF NOT EXISTS checkpoints (
    job_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    checksum TEXT NOT NULL,
    PRIMARY KEY (job_id, segment_id)
);
CREATE INDEX IF NOT EXISTS idx_segments_job_start
    ON segments (job_id, start_ms);
CREATE INDEX IF NOT EXISTS idx_jobs_tenant_state
    ON jobs (tenant, state);
"""

MIGRATIONS = [
    ("001_jobs_segments_captions_checkpoints", POSTGRES_DDL),
]

SEED_ROWS = [
    {"table": "jobs", "id": "job-seed-17141", "tenant": "seed-tenant",
     "title": "seeded demo", "state": "queued"},
    {"table": "segments", "job_id": "job-seed-17141", "segment_id": "v1",
     "kind": "video", "start_ms": 0, "end_ms": 4000, "bitrate_kbps": 6000},
    {"table": "segments", "job_id": "job-seed-17141", "segment_id": "v2",
     "kind": "video", "start_ms": 4500, "end_ms": 9000, "bitrate_kbps": 6000},
]


def schema_tables():
    """Table names in creation order, for health and docs output."""
    return ["jobs", "segments", "captions", "checkpoints"]


def migration_names():
    return [name for name, _ddl in MIGRATIONS]
