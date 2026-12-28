import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

from streamforge import analyze_stream, normalize_segments, synthetic_samples


class AnalyzeStreamTests(unittest.TestCase):
    def test_empty_stream(self):
        r = analyze_stream(iter([]))
        self.assertEqual(r["count"], 0)
        self.assertEqual(r["peak"], 0.0)
        self.assertEqual(r["rms"], 0.0)
        self.assertEqual(r["duration_s"], 0.0)

    def test_peak_uses_absolute_value(self):
        r = analyze_stream([0.1, -0.9, 0.3])
        self.assertAlmostEqual(r["peak"], 0.9)

    def test_rms_and_mean_exact(self):
        r = analyze_stream([1.0, -1.0, 1.0, -1.0])
        self.assertAlmostEqual(r["rms"], 1.0)
        self.assertAlmostEqual(r["mean"], 0.0)
        r2 = analyze_stream([0.5, 0.5])
        self.assertAlmostEqual(r2["rms"], 0.5)
        self.assertAlmostEqual(r2["mean"], 0.5)

    def test_zero_crossings_across_chunk_boundary(self):
        data = [0.5, -0.5, 0.5, -0.5, 0.5]
        r = analyze_stream(iter(data), chunk_size=2)
        self.assertEqual(r["zero_crossings"], 4)

    def test_clipped_counts_both_polarities(self):
        r = analyze_stream([1.0, -1.0, 0.999, -0.5, 0.2])
        self.assertEqual(r["clipped"], 3)

    def test_duration_uses_sample_rate(self):
        r = analyze_stream([0.0] * 4800, sample_rate=48000)
        self.assertAlmostEqual(r["duration_s"], 0.1)

    def test_generator_input_not_list(self):
        r = analyze_stream(x / 10 for x in range(-5, 6))
        self.assertEqual(r["count"], 11)
        self.assertAlmostEqual(r["peak"], 0.5)

    def test_invalid_chunk_and_rate(self):
        with self.assertRaises(ValueError):
            analyze_stream([0.1], chunk_size=0)
        with self.assertRaises(ValueError):
            analyze_stream([0.1], sample_rate=0)

    def test_chunk_size_does_not_change_result(self):
        data = list(synthetic_samples(7, 5000))
        a = analyze_stream(iter(data), chunk_size=16)
        b = analyze_stream(iter(data), chunk_size=4096)
        self.assertEqual(a["count"], b["count"])
        self.assertAlmostEqual(a["rms"], b["rms"], places=9)
        self.assertEqual(a["zero_crossings"], b["zero_crossings"])


class NormalizeSegmentsTests(unittest.TestCase):
    def seg(self, sid, start, end, kind="video", br=6000):
        return {"id": sid, "start_ms": start, "end_ms": end,
                "kind": kind, "bitrate_kbps": br}

    def test_sorts_and_dedupes_by_id(self):
        r = normalize_segments([self.seg("b", 4000, 8000),
                                self.seg("a", 0, 4000),
                                self.seg("a", 0, 4000)])
        self.assertEqual([s["id"] for s in r["segments"]], ["a", "b"])
        self.assertEqual(r["total_duration_ms"], 8000)

    def test_gap_detection_per_kind(self):
        r = normalize_segments([
            self.seg("v1", 0, 4000), self.seg("v2", 4500, 9000),
            self.seg("a1", 0, 9000, kind="audio", br=192)])
        self.assertEqual(len(r["gaps"]), 1)
        self.assertEqual(r["gaps"][0]["kind"], "video")
        self.assertEqual(r["gaps"][0]["duration_ms"], 500)

    def test_no_gap_when_contiguous(self):
        r = normalize_segments([self.seg("a", 0, 1000), self.seg("b", 1000, 2000)])
        self.assertEqual(r["gaps"], [])

    def test_invalid_segment_rejected(self):
        with self.assertRaises(ValueError):
            normalize_segments([self.seg("x", 1000, 1000)])
        with self.assertRaises(ValueError):
            normalize_segments([self.seg("x", 0, 1000, kind="text")])
        with self.assertRaises(ValueError):
            normalize_segments([self.seg("x", 0, 1000, br=0)])

    def test_empty(self):
        r = normalize_segments([])
        self.assertEqual(r["segments"], [])
        self.assertEqual(r["total_duration_ms"], 0)

    def test_input_not_mutated(self):
        src = [self.seg("b", 4000, 8000), self.seg("a", 0, 4000)]
        snapshot = [dict(s) for s in src]
        normalize_segments(src)
        self.assertEqual(src, snapshot)


class SyntheticTests(unittest.TestCase):
    def test_same_seed_same_sequence(self):
        a = list(synthetic_samples(42, 200))
        b = list(synthetic_samples(42, 200))
        self.assertEqual(a, b)

    def test_different_seed_differs(self):
        a = list(synthetic_samples(42, 200))
        b = list(synthetic_samples(43, 200))
        self.assertNotEqual(a, b)

    def test_amplitude_bound(self):
        data = list(synthetic_samples(1, 5000, amplitude=0.5))
        self.assertTrue(all(abs(x) <= 1.0 for x in data))
        self.assertLessEqual(max(abs(x) for x in data), 0.5)


if __name__ == "__main__":
    unittest.main()
