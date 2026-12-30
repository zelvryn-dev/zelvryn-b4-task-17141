# Checkpoint M1: Segment ingest and loudness analysis

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m1_ingest.py

Modules:
1. workspace/streamforge/probe_parser.py
2. workspace/streamforge/segment_packager.py

Invariants:
1. analyze_stream is single pass with O(chunk_size) memory
2. peak uses absolute value and clipping counts both polarities
3. zero crossings are counted across chunk boundaries
4. normalize_segments dedupes by id and reports per kind gaps
5. synthetic_samples is deterministic per integer seed
