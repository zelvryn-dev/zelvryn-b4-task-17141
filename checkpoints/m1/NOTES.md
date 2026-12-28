# Checkpoint M1: Segment ingest and loudness analysis

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m1_ingest.py

Invariants:
- analyze_stream is single pass with O(chunk_size) memory
- peak uses absolute value and clipping counts both polarities
- zero crossings are counted across chunk boundaries
- normalize_segments dedupes by id and reports per kind gaps
