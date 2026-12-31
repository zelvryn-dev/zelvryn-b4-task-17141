# StreamForge: sustained maintenance of a media pipeline

## Bottleneck profile and measurable targets

The hot path is sample analysis over captures that can run for hours.
The design targets are stated before any feature work because they
constrain every later milestone:

1. Memory cap: analyze_stream uses O(chunk_size) memory. Analyzing
   1,000,000 generated samples must keep peak traced Python allocation
   under 4 MiB. Materializing the stream is a defect, not a tradeoff.
2. Throughput floor: 300,000 samples must analyze in under 10 seconds
   on a modest CI core, and the reference runs far faster than that.
3. Determinism: every synthetic input derives from an explicit integer
   seed. Same seed, same samples, same manifest checksum, same
   reprocessing state, on every run and every machine.
4. Planning latency: bitrate ladder and contact sheet planning are
   O(rungs) and O(count). Two thousand ladder plans must finish in
   under 5 seconds.
5. Idempotence: migration and reprocessing are safe to rerun after a
   crash. A second run changes nothing and reports zero new work.
6. Scheduler latency: quota admission and upload resume planning are
   counting and arithmetic, never scans over encode history.

## Context and module map

StreamForge is an audio and video processing service maintained
across four requirement rounds. Each round builds on invariants from
the earlier rounds, so a fix that breaks an earlier contract fails
the later milestones. The workspace ships a service package under
workspace/streamforge with a baseline implementation spread
across the modules that own each contract:

1. media_models.py: segment, caption, frame, rendition and job
   models, canonical JSON, sha256 helpers, regression guard.
2. probe_parser.py: ffprobe style parsing, loudness windows,
   analyze_stream and synthetic_samples.
3. segment_packager.py: normalize_segments plus HLS master and media
   playlist rendering.
4. subtitle_track.py: caption drift correction, keyframe index and
   WebVTT render and parse.
5. abr_ladder.py: bitrate ladder and contact sheet planning.
6. job_store.py: manifest migration, checkpoint resume reprocessing
   and the SQLite backed job store.
7. transcode_dag.py: transcode task graph, watermark step, retries.
8. quota_scheduler.py: per tenant concurrency quotas, token bucket,
   chunked upload resume planning.
9. webhook_notifier.py: signed lifecycle webhooks and backoff.
10. http_control_api.py: pure function control router plus a stdlib
    http.server handler factory.
11. sql_schema.py: Postgres and SQLite DDL, migrations, seed rows.
12. seed_data.py and config.py: deterministic fixtures and settings.
13. core.py: the public API facade and run_pipeline wiring.
14. pg_store.py: Postgres job store over the real pg8000 driver.
15. cache_store.py: job summary cache over the real redis client,
    with an in-process memory cache for offline runs only.
16. http_service.py: ThreadingHTTPServer socket shell with injected
    dispatch and health callbacks.

Implement the public API exported by workspace/streamforge/__init__.py
using the Python standard library plus the two pinned drivers in
requirements.lock: pg8000 1.31.2 for Postgres and redis 5.2.1 for
the cache. Do not add other dependencies. The compose environment
provides Postgres 16.4 and Redis 7.2 services on an internal network,
an api service running the real HTTP server, a solve service that
mounts only the workspace, and a verify service that runs the full
suite including live integration checks. The single init script
under db/init creates the schema and seed rows. Offline, the same
schema runs on SQLite and the cache falls back to memory, so unit
tests stay hermetic without any server.

Service contract: when PGHOST is set, jobs and checkpoints persist
in Postgres through pg8000.dbapi transactions. When REDIS_HOST is
set, job summaries are cached with setex and a 300 second TTL and
done sets are stored with sadd through redis.Redis. The HTTP
service binds a TCP port and exposes GET /health, which probes
Postgres with SELECT 1 and Redis with PING on every request, the
job routes from the control router, and POST /pipeline, which runs
the installed core implementation through an injected callback.

## M1: segment ingest and loudness analysis

analyze_stream(samples, chunk_size=1024, sample_rate=48000) consumes
any iterable, including a generator, in bounded memory and returns a
dict with count, peak (maximum absolute value), rms, mean,
zero_crossings (sign changes, including across chunk boundaries),
clipped (samples with absolute value at least 0.999) and duration_s.
Empty input returns zeros. Non positive chunk_size or sample_rate
raises ValueError.

normalize_segments(segments) takes dicts with id, start_ms, end_ms,
kind (audio or video) and bitrate_kbps. It dedupes by id keeping the
first occurrence, sorts by start_ms then kind then id, reports gaps
per kind where a segment starts after the furthest end seen so far in
that kind, and returns segments, gaps and total_duration_ms. Each
gap dict carries kind, start_ms, end_ms and duration_ms (the gap
length, end_ms minus start_ms). Invalid
ranges, kinds or bitrates raise ValueError. Inputs are never mutated.

synthetic_samples(seed, count, amplitude=0.8) returns an iterator of
deterministic samples bounded by amplitude in absolute value. The same
seed reproduces the same sequence and a different seed changes it.

## M2: caption timing and keyframe index

correct_caption_drift(captions, anchors) fits a linear map from
observed to true milliseconds by least squares over anchor pairs.
Zero anchors means identity, one anchor means a pure shift, and a
degenerate anchor set falls back to a mean shift. The slope is clamped
to the range 0.5 to 2.0. Output captions keep id and text, start_ms is
clamped to be non negative and non decreasing across the list, and
every caption lasts at least 100 ms. Inputs are never mutated. This
round depends on M1 segment timing being exact, because corrected
captions are later embedded in the M4 manifest.

build_keyframe_index(frames, max_interval_ms=2000,
scene_threshold=0.8) returns sorted pts_ms values selecting the first
frame, every frame whose scene_score reaches the threshold, and any
frame at least max_interval_ms after the last selected frame.

## M3: adaptive ladder and contact sheet under budget

plan_bitrate_ladder(width, height, source_bitrate_kbps,
budget_kbps=None) returns rungs for standard heights 2160, 1440,
1080, 720, 480, 360 and 240 that do not exceed the source height, or
a single rung at the source height when the source is smaller than
240. Widths scale proportionally and stay even. The top rung bitrate
equals the source bitrate capped by the budget, lower rungs decrease
strictly, and no rung exceeds the budget or drops below 50 kbps.

plan_contact_sheet(duration_ms, count, thumb_width=320,
thumb_height=180) places count timestamps evenly between 5 percent
and 95 percent of the duration inclusive, with a single thumbnail at
the midpoint. It returns timestamps_ms, cols, rows, thumb_width,
thumb_height, sheet_width and sheet_height, where cols is the ceiling
of the square root of count.

## M4: schema migration, checkpoint resume, regression guard

migrate_manifest(manifest) upgrades version 1 manifests (segment
start and end in seconds, bitrate field) and version 2 manifests
(millisecond fields plus captions) to version 3 with segments,
captions, ladder, keyframes and a sha256 checksum over the canonical
JSON body (sorted keys, compact separators, covering title, segments,
captions, ladder and keyframes). Migration is idempotent and never
mutates its input. Unknown versions raise ValueError.

reprocess(manifest, state=None) processes manifest segments in start
order, skipping ids already present in state done, and returns
results with id, status, duration_ms and a sha256 checksum of the
canonical segment JSON, plus skipped count and the new state. Rerunning
with the returned state processes nothing. This is the checkpoint
resume contract that makes long maintenance jobs crash safe.

regression_guard(baseline, current, tolerances) compares numeric
metrics and returns passed plus a regressions list with metric,
baseline, current and delta. A missing metric is a regression.

run_pipeline(seed=17141) wires all four milestones and the service
extras together on seeded synthetic data and returns a deterministic
summary. The CLI entry python3 -m streamforge [seed] prints that
summary as JSON, and workspace/bench.py measures analyzer throughput
and peak memory.

## Acceptance

All behavior tests pass, the unmodified baseline fails them, and the
performance bounds above hold. The live integration checks pass
against real Postgres, Redis and HTTP services in the compose verify
run. Only the standard library plus pg8000 and redis are allowed.
