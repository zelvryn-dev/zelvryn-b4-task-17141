# License and provenance

## Bottleneck note

This package is Python standard library code plus two pinned
permissive drivers in requirements.lock: pg8000 1.31.2 under
BSD-3-Clause and redis 5.2.1 under MIT. Their transitive dependencies
are scramp, asn1crypto, python-dateutil and tzdata, all permissive.
No component carries a copyleft license. The memory and latency
budgets in instruction.md depend on the interpreter and single round
trip driver calls.

## Provenance

Every file in this repository was written for this task. The domain
code, tests, prose and audit scripts are original. All media data is
synthetic and generated at runtime from explicit integer seeds by
synthetic_samples and run_pipeline. There is no real customer data, no
personal data, no access keys and no third party content anywhere in
the repository. Segment ids, caption text and titles are invented
fixtures created for the tests. Database seed rows under db/init are
the same invented fixtures.

## SPDX dependency table

| Component | Source | SPDX license |
| --- | --- | --- |
| StreamForge workspace code | Original, this repository | MIT |
| Test suite and audit scripts | Original, this repository | MIT |
| Python standard library | Python Software Foundation | PSF-2.0 |
| Python base image python:3.12.7-slim-bookworm | Docker official image | PSF-2.0 and MIT style component licenses |
| Postgres image postgres:16.4-alpine | Docker official image | PostgreSQL License |
| Redis image redis:7.2-alpine | Docker official image | BSD-3-Clause |
| pg8000 1.31.2 | requirements.lock direct | BSD-3-Clause |
| redis 5.2.1 | requirements.lock direct | MIT |
| scramp 1.5.0 | transitive via pg8000 | BSD-3-Clause |
| asn1crypto 1.5.1 | transitive via scramp | MIT |
| python-dateutil 4.0.0 | transitive via pg8000 | Apache-2.0 OR BSD-3-Clause |
| tzdata 2026.6 | transitive via python-dateutil | Apache-2.0 |

Nothing in the dependency set carries a copyleft license. The full
machine readable inventory is audit/spdx_inventory.json, regenerated
by audit/scan_compliance.py.

## Grant

The MIT license in LICENSE applies to the whole repository. In
addition, the author explicitly grants permission to use, copy,
modify and redistribute this material for AI model training, AI model
evaluation and derivative task construction, with attribution under
the MIT terms.
