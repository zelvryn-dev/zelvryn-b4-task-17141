# StreamForge media maintenance task

## Bottleneck profile and targets

Sample analysis is the hot path and capture length is unbounded, so
the analyzer is single pass with O(chunk_size) memory. Targets, all
checked by tests or bench runs with fixed seed 17141:

1. Memory cap: peak traced allocation under 4 MiB while analyzing
   1,000,000 generated samples. Measured reference peak: 135,624
   bytes. The unmodified baseline materializes the stream and traced
   32,512,624 bytes in the same test, which is why it fails.
2. Throughput: end to end generation plus analysis measured at
   158,208 samples per second for 1,000,000 samples in 6.32 s in the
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

The workspace baseline is deliberately incomplete. Two independent
implementations pass the behavior suite: solution/reference.patch
(raw power sums, float least squares, pixel ratio ladder) and
solution/alt_impl.patch (Welford online statistics, exact rational
drift fit, ratio table ladder, stepwise migration chain).

## Measured results in the author sandbox

Offline sandbox runs, Python 3.12 standard library only. No container
build time is claimed; Dockerfile and docker-compose.yml are provided
for containerized reruns.

1. Nop baseline: 65 tests, FAILED with 38 failures and 1 error
   (audit/nop_result.txt).
2. Reference: 65 tests, OK in 8.181 s (audit/oracle_result.txt).
3. Alternative implementation: 65 tests, OK in 7.915 s
   (audit/alt_impl_result.txt).
4. Negative controls: 5 of 5 broken variants rejected
   (audit/negative_controls.txt).
5. Mutation testing: 29 of 29 semantic mutants detected, detection rate
   1.0 (audit/mutation_report.json).
6. Milestone checkpoint replay: M1 to M4 all passed
   (audit/milestones_report.json, milestones/trace.jsonl).
7. Compliance scan: 0 external dependencies, 0 pip dependencies, 0
   copyleft dependencies, 0 key pattern hits
   (audit/compliance_scan.txt, audit/spdx_inventory.json).

## Clone and verify

    git clone https://github.com/zelvryn-dev/zelvryn-b4-task-17141.git
    cd zelvryn-b4-task-17141
    sh audit/verify_all.sh
    sha256sum -c audit/SHA256SUMS

verify_all.sh runs nop, reference and alternative variants in clean
copies, then negative controls, mutation testing, milestone replay,
the compliance scan, a bench smoke run and the sha256 manifest check.
Set VERIFY_DOCKER=1 to also run the compose verify service when a
Docker daemon is available. The solve service mounts only the
workspace, isolated from tests, solution, checkpoints and audit.

## Layout

1. instruction.md: solver facing specification with budgets first.
2. workspace/streamforge: baseline package and bench.py.
3. tests: 65 behavior tests across milestones, perf bounds and
   anti-cheat checks.
4. solution: solve.sh, reference.patch, alt_impl.patch.
5. milestones and checkpoints: DAG, trace log and per milestone
   invariant notes.
6. audit: verification scripts and saved real outputs.

## License

MIT, see LICENSE and LICENSE_AND_PROVENANCE.md. The provenance file
includes an explicit grant for AI training, evaluation and
modification. All data is synthetic and seed generated.
