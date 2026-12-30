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
INSERT INTO jobs (id, tenant, title, state)
VALUES ('job-seed-17141', 'seed-tenant', 'seeded demo', 'queued')
ON CONFLICT (id) DO NOTHING;
INSERT INTO segments (job_id, segment_id, kind, start_ms, end_ms, bitrate_kbps)
VALUES ('job-seed-17141', 'v1', 'video', 0, 4000, 6000),
       ('job-seed-17141', 'v2', 'video', 4500, 9000, 6000)
ON CONFLICT (job_id, segment_id) DO NOTHING;
