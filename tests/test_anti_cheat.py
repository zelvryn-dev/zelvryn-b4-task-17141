import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

import random

from streamforge import analyze_stream, correct_caption_drift, migrate_manifest


class AntiCheatTests(unittest.TestCase):
    def test_analyzer_matches_independent_computation(self):
        rng = random.Random(20261228)
        data = [rng.uniform(-1, 1) for _ in range(3000)]
        expected_rms = math.sqrt(sum(x * x for x in data) / len(data))
        expected_peak = max(abs(x) for x in data)
        r = analyze_stream(iter(data), chunk_size=128)
        self.assertAlmostEqual(r["rms"], expected_rms, places=9)
        self.assertAlmostEqual(r["peak"], expected_peak, places=12)

    def test_no_state_leak_between_calls(self):
        first = analyze_stream([1.0, 1.0, 1.0])
        second = analyze_stream([0.0, 0.0])
        self.assertAlmostEqual(first["peak"], 1.0)
        self.assertAlmostEqual(second["peak"], 0.0)
        self.assertEqual(second["count"], 2)

    def test_drift_not_identity_for_random_anchors(self):
        caps = [{"id": "c", "start_ms": 5000, "end_ms": 6000, "text": "x"}]
        out = correct_caption_drift(caps, [(0, 1000), (10000, 11000)])
        self.assertEqual(out[0]["start_ms"], 6000)

    def test_migration_checksum_not_constant(self):
        sums = set()
        for i in range(5):
            m = migrate_manifest({"version": 1, "title": "t%d" % i,
                                  "segments": []})
            sums.add(m["checksum"])
        self.assertEqual(len(sums), 5)


if __name__ == "__main__":
    unittest.main()
