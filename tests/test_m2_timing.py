import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

from streamforge import build_keyframe_index, correct_caption_drift


class DriftTests(unittest.TestCase):
    def caps(self):
        return [{"id": "c1", "start_ms": 1020, "end_ms": 2040, "text": "one"},
                {"id": "c2", "start_ms": 3060, "end_ms": 4080, "text": "two"}]

    def test_linear_drift_recovered(self):
        out = correct_caption_drift(self.caps(), [(0, 0), (10200, 10000)])
        self.assertEqual(out[0]["start_ms"], 1000)
        self.assertEqual(out[0]["end_ms"], 2000)
        self.assertEqual(out[1]["start_ms"], 3000)

    def test_identity_without_anchors(self):
        out = correct_caption_drift(self.caps(), [])
        self.assertEqual(out[0]["start_ms"], 1020)

    def test_single_anchor_shift(self):
        out = correct_caption_drift(self.caps(), [(1020, 1000)])
        self.assertEqual(out[0]["start_ms"], 1000)
        self.assertEqual(out[1]["start_ms"], 3040)

    def test_offset_and_slope_together(self):
        caps = [{"id": "c", "start_ms": 1500, "end_ms": 2500, "text": "x"}]
        out = correct_caption_drift(caps, [(500, 0), (10500, 10000)])
        self.assertEqual(out[0]["start_ms"], 1000)
        self.assertEqual(out[0]["end_ms"], 2000)

    def test_min_duration_and_nonnegative(self):
        caps = [{"id": "c", "start_ms": 10, "end_ms": 20, "text": "x"}]
        out = correct_caption_drift(caps, [(10, -500)])
        self.assertGreaterEqual(out[0]["start_ms"], 0)
        self.assertGreaterEqual(out[0]["end_ms"] - out[0]["start_ms"], 100)

    def test_monotonic_starts(self):
        caps = [{"id": "a", "start_ms": 2000, "end_ms": 3000, "text": "a"},
                {"id": "b", "start_ms": 1000, "end_ms": 1500, "text": "b"}]
        out = correct_caption_drift(caps, [])
        self.assertLessEqual(out[0]["start_ms"], out[1]["start_ms"])

    def test_input_not_mutated_and_text_kept(self):
        src = self.caps()
        out = correct_caption_drift(src, [(0, 0), (10200, 10000)])
        self.assertEqual(src[0]["start_ms"], 1020)
        self.assertEqual(out[0]["text"], "one")


class KeyframeTests(unittest.TestCase):
    def frames(self, n=19, scene_at=None):
        return [{"pts_ms": i * 500,
                 "scene_score": 0.9 if i == scene_at else 0.1}
                for i in range(n)]

    def test_interval_selection(self):
        idx = build_keyframe_index(self.frames(), max_interval_ms=2000)
        self.assertEqual(idx, [0, 2000, 4000, 6000, 8000])

    def test_scene_cut_forces_keyframe(self):
        idx = build_keyframe_index(self.frames(scene_at=7), max_interval_ms=2000)
        self.assertIn(3500, idx)
        self.assertEqual(idx[0], 0)

    def test_empty_and_single(self):
        self.assertEqual(build_keyframe_index([]), [])
        self.assertEqual(build_keyframe_index(
            [{"pts_ms": 100, "scene_score": 0.0}]), [100])

    def test_unsorted_input_sorted_output(self):
        frames = list(reversed(self.frames()))
        idx = build_keyframe_index(frames, max_interval_ms=2000)
        self.assertEqual(idx, sorted(idx))
        self.assertEqual(idx[0], 0)

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            build_keyframe_index(self.frames(), max_interval_ms=0)

    def test_gap_never_exceeds_interval_plus_frame_step(self):
        idx = build_keyframe_index(self.frames(n=41), max_interval_ms=3000)
        gaps = [b - a for a, b in zip(idx, idx[1:])]
        self.assertTrue(all(g <= 3000 for g in gaps))


if __name__ == "__main__":
    unittest.main()
