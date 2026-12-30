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
5. audit/run_model_trial.py records that the baseline and a naive
   single fix both fail the full suite in isolated sandbox copies.
6. tests/test_service_modules.py pins the correct service modules
   (graph, quota, webhook, control router, job store, schema,
   playlists, WebVTT) so a solver cannot gut them to pass.

## Isolation

The solve service in docker-compose.yml mounts only the workspace
and talks to the Postgres db service over the compose network. Tests,
solution, checkpoints and audit material are not visible to a solver
container, and the Dockerfile copies only workspace code plus
instruction.md. The verify service mounts the whole repository and
runs audit/verify_all.sh.
