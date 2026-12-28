import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

from streamforge import plan_bitrate_ladder, plan_contact_sheet


class LadderTests(unittest.TestCase):
    def test_top_rung_capped_by_budget(self):
        ladder = plan_bitrate_ladder(1920, 1080, 8000, budget_kbps=6000)
        self.assertEqual(ladder[0]["height"], 1080)
        self.assertEqual(ladder[0]["bitrate_kbps"], 6000)

    def test_heights_descending_standard(self):
        ladder = plan_bitrate_ladder(1920, 1080, 8000)
        heights = [r["height"] for r in ladder]
        self.assertEqual(heights, sorted(heights, reverse=True))
        self.assertIn(720, heights)
        self.assertIn(480, heights)
        self.assertNotIn(1440, heights)

    def test_bitrates_strictly_decreasing_and_capped(self):
        ladder = plan_bitrate_ladder(3840, 2160, 20000, budget_kbps=12000)
        rates = [r["bitrate_kbps"] for r in ladder]
        self.assertTrue(all(a > b for a, b in zip(rates, rates[1:])))
        self.assertTrue(all(r <= 12000 for r in rates))
        self.assertTrue(all(r >= 50 for r in rates))

    def test_widths_even_and_proportional(self):
        ladder = plan_bitrate_ladder(1920, 1080, 8000)
        for rung in ladder:
            self.assertEqual(rung["width"] % 2, 0)
            self.assertAlmostEqual(rung["width"] / rung["height"],
                                   1920 / 1080, delta=0.02)

    def test_small_source_single_rung(self):
        ladder = plan_bitrate_ladder(320, 180, 800)
        self.assertEqual(len(ladder), 1)
        self.assertEqual(ladder[0]["height"], 180)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            plan_bitrate_ladder(0, 1080, 8000)
        with self.assertRaises(ValueError):
            plan_bitrate_ladder(1920, 1080, 8000, budget_kbps=0)


class ContactSheetTests(unittest.TestCase):
    def test_timestamps_inside_trim_window(self):
        sheet = plan_contact_sheet(10000, 5)
        self.assertEqual(sheet["timestamps_ms"][0], 500)
        self.assertEqual(sheet["timestamps_ms"][-1], 9500)
        self.assertEqual(len(sheet["timestamps_ms"]), 5)

    def test_even_spacing(self):
        stamps = plan_contact_sheet(10000, 5)["timestamps_ms"]
        diffs = [b - a for a, b in zip(stamps, stamps[1:])]
        self.assertTrue(all(abs(d - 2250) <= 1 for d in diffs))

    def test_single_thumbnail_midpoint(self):
        sheet = plan_contact_sheet(8000, 1)
        self.assertEqual(sheet["timestamps_ms"], [4000])
        self.assertEqual((sheet["cols"], sheet["rows"]), (1, 1))

    def test_grid_geometry(self):
        sheet = plan_contact_sheet(9000, 9, thumb_width=320, thumb_height=180)
        self.assertEqual((sheet["cols"], sheet["rows"]), (3, 3))
        self.assertEqual(sheet["sheet_width"], 960)
        self.assertEqual(sheet["sheet_height"], 540)
        sheet10 = plan_contact_sheet(9000, 10)
        self.assertGreaterEqual(sheet10["cols"] * sheet10["rows"], 10)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            plan_contact_sheet(0, 4)
        with self.assertRaises(ValueError):
            plan_contact_sheet(1000, 0)


if __name__ == "__main__":
    unittest.main()
