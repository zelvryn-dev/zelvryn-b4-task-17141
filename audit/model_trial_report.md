# Model trial report

Isolated attempts were executed in clean sandbox copies of
this repository, offline, with the Python standard library
only. No container build time is claimed; Dockerfile and
docker-compose.yml are provided for containerized reruns.

- baseline_unmodified: passed=False, Ran 84 tests in 3.668s, FAILED (failures=38, errors=1), elapsed 3.809 s
- naive_peak_only_fix: passed=False, Ran 84 tests in 3.556s, FAILED (failures=37, errors=1), elapsed 3.697 s
- reference_patch: passed=True, Ran 84 tests in 6.251s, OK, elapsed 6.402 s

Reading: the baseline and the naive single fix both fail,
which shows the suite cannot be passed by spot repairs.
The reference passes the full suite. Per attempt detail
is in audit/model_trial_log.jsonl.
