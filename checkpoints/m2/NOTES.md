# Checkpoint M2: Caption drift correction and keyframe index

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m2_timing.py

Modules:
1. workspace/streamforge/subtitle_track.py

Invariants:
1. drift map is least squares over anchors with slope clamp 0.5 to 2.0
2. caption starts are non negative and non decreasing
3. every caption lasts at least 100 ms
4. keyframe gaps never exceed max_interval_ms plus one frame step
