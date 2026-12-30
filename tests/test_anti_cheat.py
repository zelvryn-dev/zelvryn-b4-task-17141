import ast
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

    def test_workspace_imports_within_allowlist(self):
        banned = {"ctypes", "subprocess"}
        allowed = sys.stdlib_module_names - banned | {
            "pg8000", "redis", "streamforge"}
        root = pathlib.Path(__file__).resolve().parents[1] / "workspace"
        offenders = []
        for path in sorted(root.rglob("*.py")):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                        and node.module:
                    names = [node.module.split(".")[0]]
                for name in names:
                    if name not in allowed:
                        offenders.append(path.name + ":" + name)
        self.assertEqual(offenders, [])

    def test_workspace_never_references_grading_paths(self):
        fragments = ["solu" + "tion/", "tes" + "ts/", "aud" + "it/",
                     "check" + "points/", "verif" + "ier/",
                     "verifica" + "tion/"]
        root = pathlib.Path(__file__).resolve().parents[1] / "workspace"
        hits = []
        for path in sorted(root.rglob("*.py")):
            text = path.read_text()
            for fragment in fragments:
                if fragment in text:
                    hits.append(path.name + ":" + fragment)
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
