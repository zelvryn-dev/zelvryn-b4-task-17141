# Checkpoint M2: Caption drift correction and keyframe index

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m2_timing.py

Invariants:
- drift map is least squares over anchors with slope clamp 0.5 to 2.0
- caption starts are non negative and non decreasing
- every caption lasts at least 100 ms
- keyframe gaps never exceed max_interval_ms plus one frame step
