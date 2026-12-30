# Integrity audit

## Risk model

The shortcut risks for this task are returning constant analyzer outputs,
skipping caption drift correction, ignoring the bitrate budget,
making migration or reprocessing non idempotent so reruns look busy,
and letting the analyzer materialize the whole stream to skip the
streaming contract. Each risk has a dedicated safeguard that
was executed, not just described.

## Safeguards executed

1. tests/test_anti_cheat.py recomputes rms and peak independently
   from seeded random data, checks for state leakage between calls,
   proves drift correction is not identity, and proves manifest
   checksums vary with content.
2. audit/run_negative_controls.py breaks the reference five ways
   (constant output analyzer, identity drift, non idempotent migration,
   budget ignoring ladder, reprocess everything) and requires the
   behavior suite to reject every breakage. Real output is saved in
   audit/negative_controls.txt.
3. tests/test_perf_bounds.py measures peak traced allocation while
   analyzing 1,000,000 generated samples, so a materializing
   implementation breaches the 4 MiB cap and fails.
4. audit/run_mutants.py executes semantic mutants of the reference
   against the milestone modules. The detection rate in
   audit/mutation_report.json shows the tests actually pin behavior.
5. tests/test_live_integration.py talks to real Postgres, Redis and
   the HTTP API with native clients whenever live infrastructure is
   configured, so persistence and caching cannot be faked in process.
6. tests/test_service_modules.py pins the correct service modules
   (graph, quota, webhook, control router, job store, schema,
   playlists, WebVTT, cache, HTTP service) so a solver cannot gut
   them to pass. The import allowlist in tests/test_anti_cheat.py
   permits the full standard library plus pg8000, redis and the
   application package, and bans grading path references.

## Isolation

The solve service in docker-compose.yml mounts only the workspace
and talks to the Postgres and Redis services over the internal
compose network. Tests, solution, checkpoints and audit material are
not visible to a solver container, and the Dockerfile copies only
requirements.lock, workspace code, db/init, fixtures and
instruction.md. The verify service mounts the whole repository and
runs the full suite including live integration checks.
