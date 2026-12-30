# Checkpoint M4: Migration, resume and regression guard

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m4_maintenance.py

Modules:
1. workspace/streamforge/job_store.py
2. workspace/streamforge/media_models.py
3. workspace/streamforge/core.py

Invariants:
1. migration v1 and v2 to v3 is idempotent with stable checksum
2. reprocess with returned state processes zero new segments
3. regression guard flags missing metrics and tolerance breaches
4. run_pipeline output is byte identical across repeated seeded runs
