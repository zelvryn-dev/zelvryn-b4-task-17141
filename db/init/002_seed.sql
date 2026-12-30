INSERT INTO jobs (id, tenant, title, state)
VALUES ('job-seed-17141', 'seed-tenant', 'seeded demo', 'queued')
ON CONFLICT (id) DO NOTHING;
INSERT INTO segments (job_id, segment_id, kind, start_ms, end_ms, bitrate_kbps)
VALUES ('job-seed-17141', 'v1', 'video', 0, 4000, 6000),
       ('job-seed-17141', 'v2', 'video', 4500, 9000, 6000)
ON CONFLICT (job_id, segment_id) DO NOTHING;
