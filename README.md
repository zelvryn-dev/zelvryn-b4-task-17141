# StreamForge media maintenance task

## Bottleneck profile and targets

Sample analysis is the hot path and capture length is unbounded, so
the analyzer is single pass with O(chunk_size) memory. Targets, all
checked by tests or bench runs with fixed seed 17141:

1. Memory cap: peak traced allocation under 4 MiB while analyzing
   1,000,000 generated samples. Measured reference peak: 135,184
   bytes. The unmodified baseline materializes the stream and traced
   over 32 MiB in the same test, which is why it fails.
2. Throughput: end to end generation plus analysis measured at
   200,218 samples per second for 1,000,000 samples in 4.99 s in the
   author sandbox. The test floor is 300,000 samples under 10 s.
3. Determinism: same seed gives identical samples, manifest checksum
   and reprocessing state on every run.
4. Planning latency: 2,000 bitrate ladder plans under 5 s.
5. Idempotence: migration and reprocessing reruns change nothing.

## What this is

A Harbor style expert task in the audio and video processing domain:
multi-round requirement evolution and sustained maintenance across
four interlocking milestones. M1 segment ingest and loudness
analysis, M2 caption drift correction and keyframe index, M3
adaptive bitrate ladder and contact sheet planning under a budget,
M4 schema migration v1 and v2 to v3, checkpoint resume reprocessing
and a regression guard. Later milestones embed earlier outputs, so
the invariants compound instead of resetting each round.

The workspace ships a full service package: media models, probe
parsing, segment packaging with HLS playlists, subtitle track with
WebVTT, ABR ladder, job store with SQLite persistence offline and Postgres persistence
through pg8000 in compose, a Redis backed job summary cache, a real
ThreadingHTTPServer service, transcode task graph, quota scheduler
with upload resume planning, signed webhooks, a control API router,
SQL schema and seed data, config and a wiring facade. Each contract
lives in the module that owns it. Two independent implementations pass the behavior
suite: solution/reference.patch (surgical in place fixes across six
modules, raw power sums, float least squares, pixel ratio ladder)
and solution/alt_impl.patch (self contained core, Welford online
statistics, exact rational drift fit, ratio table ladder, stepwise
migration chain). solution/solve.sh applies the reference, and
ALT=1 bash solution/solve.sh applies the alternative.

The compose environment runs real Postgres 16.4 and Redis 7.2
services on an internal bridge network, healthchecked with pg_isready
and redis-cli ping, plus an api service exposing /health and the job
routes over TCP. The solve service mounts only the workspace. The
verify service waits for db, cache and api to be healthy and runs the
full suite with REQUIRE_LIVE_INFRA=1, including live integration
checks that use native pg8000, redis and urllib clients. The
Dockerfile installs the pinned drivers from requirements.lock and
copies only requirements.lock, workspace code, db/init, fixtures and
instruction.md. Offline, the same schema runs on SQLite and the cache
falls back to memory.

## Measured results in the author sandbox

Offline sandbox runs use Python 3.12 with the pinned drivers
installed. Live runs use real Postgres and Redis servers with the
api service over TCP, matching the compose topology.

1. Nop baseline: 94 tests, FAILED with 38 failures and 1 error, live
   checks skipped offline (audit/nop_result.txt).
2. Reference: 94 tests, OK with live checks skipped offline
   (audit/oracle_result.txt).
3. Alternative implementation: 94 tests, OK with live checks skipped
   offline (audit/alt_impl_result.txt).
4. Live integration: reference and alternative pass the full suite
   including 4 live checks against real Postgres, Redis and HTTP;
   the baseline fails the live run as well.
5. Negative controls: 5 of 5 broken variants rejected
   (audit/negative_controls.txt).
6. Mutation testing: 33 of 33 semantic mutants detected, detection
   rate 1.0 (audit/mutation_report.json).
7. Milestone checkpoint replay: M1 to M4 all passed
   (audit/milestones_report.json).
8. Compliance scan: 0 disallowed dependencies, 6 pinned pip
   dependencies, 0 copyleft dependencies, 0 key pattern hits
   (audit/compliance_scan.txt, audit/spdx_inventory.json).

## Clone and verify

    git clone https://github.com/zelvryn-dev/zelvryn-b4-task-17141.git
    cd zelvryn-b4-task-17141
    sh audit/verify_all.sh
    sha256sum -c audit/SHA256SUMS

verify_all.sh runs nop, reference and alternative variants in clean
copies, then negative controls, mutation testing, milestone replay,
the compliance scan, a bench smoke run, static compose and Dockerfile
checks and the sha256 manifest check. With Docker available,
docker compose run --rm verify runs the full suite against live
Postgres, Redis and api services. The solve service mounts only the
workspace, isolated from tests, solution, checkpoints and audit.

## Layout

1. instruction.md: solver facing specification with budgets first.
2. workspace/streamforge: service package baseline and bench.py.
3. db/init: single Postgres schema and seed script for compose startup.
4. tests: 94 behavior tests across milestones, service modules,
   perf bounds, anti-cheat checks and live integration.
5. solution: solve.sh, reference.patch, alt_impl.patch.
6. milestones and checkpoints: DAG and per milestone invariant
   notes with verify scripts.
7. audit: verification scripts and saved real outputs.

## License

MIT, see LICENSE and LICENSE_AND_PROVENANCE.md. The provenance file
includes an explicit grant for AI training, evaluation and
modification. All data is synthetic and seed generated.
