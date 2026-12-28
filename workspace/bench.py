"""Deterministic latency and memory bench for the analyzer hot path.

Usage: python3 bench.py [sample_count] [seed]
Prints one JSON line with wall time, throughput and peak traced memory.
"""
import json
import sys
import time
import tracemalloc

from streamforge import analyze_stream, synthetic_samples


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1000000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 17141
    tracemalloc.start()
    started = time.perf_counter()
    stats = analyze_stream(synthetic_samples(seed, count), chunk_size=4096)
    elapsed = time.perf_counter() - started
    peak_bytes = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(json.dumps({
        "samples": count, "seed": seed,
        "elapsed_s": round(elapsed, 6),
        "samples_per_s": int(count / elapsed) if elapsed else 0,
        "peak_traced_bytes": peak_bytes,
        "peak": round(stats["peak"], 6), "rms": round(stats["rms"], 6),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
