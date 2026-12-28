import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

import time
import tracemalloc

from streamforge import analyze_stream, plan_bitrate_ladder, synthetic_samples


class PerfBoundTests(unittest.TestCase):
    def test_analyzer_memory_is_bounded(self):
        tracemalloc.start()
        try:
            stats = analyze_stream(synthetic_samples(99, 1000000),
                                   chunk_size=4096)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(stats["count"], 1000000)
        self.assertLess(peak, 4 * 1024 * 1024)

    def test_analyzer_throughput_floor(self):
        started = time.perf_counter()
        stats = analyze_stream(synthetic_samples(5, 300000), chunk_size=4096)
        elapsed = time.perf_counter() - started
        self.assertEqual(stats["count"], 300000)
        self.assertLess(elapsed, 10.0)

    def test_ladder_planning_is_cheap(self):
        started = time.perf_counter()
        for _ in range(2000):
            plan_bitrate_ladder(3840, 2160, 20000, budget_kbps=12000)
        self.assertLess(time.perf_counter() - started, 5.0)


if __name__ == "__main__":
    unittest.main()
