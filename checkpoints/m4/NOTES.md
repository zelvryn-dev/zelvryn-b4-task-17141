# Checkpoint M4: Migration, resume and regression guard

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m4_maintenance.py

Invariants:
- migration v1 and v2 to v3 is idempotent with stable checksum
- reprocess with returned state processes zero new segments
- regression guard flags missing metrics and tolerance breaches
- run_pipeline output is byte identical across repeated seeded runs
