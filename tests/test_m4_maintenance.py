import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workspace"))

import copy

from streamforge import migrate_manifest, regression_guard, reprocess, run_pipeline


def v1_manifest():
    return {"version": 1, "title": "demo", "segments": [
        {"id": "v2", "start": 4.5, "end": 9.0, "kind": "video", "bitrate": 6000},
        {"id": "v1", "start": 0.0, "end": 4.0, "kind": "video", "bitrate": 6000},
    ]}


class MigrationTests(unittest.TestCase):
    def test_v1_to_v3_fields(self):
        m = migrate_manifest(v1_manifest())
        self.assertEqual(m["version"], 3)
        self.assertEqual([s["id"] for s in m["segments"]], ["v1", "v2"])
        self.assertEqual(m["segments"][0]["start_ms"], 0)
        self.assertEqual(m["segments"][1]["start_ms"], 4500)
        self.assertEqual(m["segments"][0]["bitrate_kbps"], 6000)
        self.assertEqual(m["captions"], [])
        self.assertEqual(m["ladder"], [])
        self.assertEqual(len(m["checksum"]), 64)

    def test_migration_idempotent(self):
        once = migrate_manifest(v1_manifest())
        twice = migrate_manifest(copy.deepcopy(once))
        self.assertEqual(once, twice)

    def test_v2_preserves_captions(self):
        m = migrate_manifest({"version": 2, "title": "t", "segments": [],
                              "captions": [{"id": "c", "start_ms": 1,
                                            "end_ms": 200, "text": "hi"}]})
        self.assertEqual(m["captions"][0]["text"], "hi")
        self.assertEqual(m["version"], 3)

    def test_checksum_changes_with_content(self):
        a = migrate_manifest(v1_manifest())
        changed = v1_manifest()
        changed["title"] = "other"
        b = migrate_manifest(changed)
        self.assertNotEqual(a["checksum"], b["checksum"])

    def test_unknown_version_rejected(self):
        with self.assertRaises(ValueError):
            migrate_manifest({"version": 9, "segments": []})

    def test_input_not_mutated(self):
        src = v1_manifest()
        snapshot = copy.deepcopy(src)
        migrate_manifest(src)
        self.assertEqual(src, snapshot)


class ReprocessTests(unittest.TestCase):
    def test_first_run_processes_all_second_skips_all(self):
        m = migrate_manifest(v1_manifest())
        first = reprocess(m)
        self.assertEqual(len(first["results"]), 2)
        self.assertEqual(first["skipped"], 0)
        second = reprocess(m, first["state"])
        self.assertEqual(second["results"], [])
        self.assertEqual(second["skipped"], 2)
        self.assertEqual(second["state"]["done"], first["state"]["done"])

    def test_resume_from_partial_state(self):
        m = migrate_manifest(v1_manifest())
        out = reprocess(m, {"done": ["v1"], "version": 3})
        self.assertEqual([r["id"] for r in out["results"]], ["v2"])
        self.assertEqual(out["skipped"], 1)
        self.assertEqual(out["state"]["done"], ["v1", "v2"])

    def test_deterministic_checksums_and_durations(self):
        m = migrate_manifest(v1_manifest())
        a = reprocess(m)
        b = reprocess(m)
        self.assertEqual(a, b)
        durations = {r["id"]: r["duration_ms"] for r in a["results"]}
        self.assertEqual(durations, {"v1": 4000, "v2": 4500})

    def test_state_input_not_mutated(self):
        m = migrate_manifest(v1_manifest())
        state = {"done": ["v1"], "version": 3}
        reprocess(m, state)
        self.assertEqual(state["done"], ["v1"])


class GuardTests(unittest.TestCase):
    def test_within_tolerance_passes(self):
        r = regression_guard({"rms": 0.5, "peak": 0.8},
                             {"rms": 0.55, "peak": 0.82},
                             {"rms": 0.1, "peak": 0.1})
        self.assertTrue(r["passed"])
        self.assertEqual(r["regressions"], [])

    def test_breach_reported_with_delta(self):
        r = regression_guard({"rms": 0.5}, {"rms": 0.9}, {"rms": 0.1})
        self.assertFalse(r["passed"])
        self.assertEqual(r["regressions"][0]["metric"], "rms")
        self.assertAlmostEqual(r["regressions"][0]["delta"], 0.4)

    def test_missing_metric_is_regression(self):
        r = regression_guard({"rms": 0.5}, {}, {"rms": 0.1})
        self.assertFalse(r["passed"])
        self.assertIsNone(r["regressions"][0]["current"])


class PipelineTests(unittest.TestCase):
    def test_pipeline_deterministic(self):
        a = run_pipeline(17141)
        b = run_pipeline(17141)
        self.assertEqual(a, b)

    def test_pipeline_interlocks_milestones(self):
        r = run_pipeline(17141)
        self.assertEqual(r["stats"]["count"], 48000)
        self.assertEqual(len(r["segments"]["segments"]), 4)
        self.assertEqual(len(r["segments"]["gaps"]), 1)
        self.assertEqual(r["captions"][0]["start_ms"], 1000)
        self.assertIn(3500, r["keyframes"])
        self.assertEqual(r["ladder"][0]["bitrate_kbps"], 6000)
        self.assertEqual(r["manifest"]["version"], 3)
        self.assertEqual(r["manifest"]["captions"], r["captions"])
        self.assertEqual(len(r["reprocess_first"]["results"]), 2)
        self.assertEqual(r["reprocess_second"]["results"], [])
        self.assertTrue(r["guard"]["passed"])

    def test_pipeline_seed_changes_stats(self):
        a = run_pipeline(1)
        b = run_pipeline(2)
        self.assertNotEqual(a["stats"]["rms"], b["stats"]["rms"])


if __name__ == "__main__":
    unittest.main()
