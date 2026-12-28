"""Negative controls: cheating or partial variants must be rejected.

Each control starts from the reference implementation, sabotages one
contract, and runs the relevant behavior tests. A control passes this
audit only when the test suite rejects the sabotaged code.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import apply_patch, clean_copy, run_tests

CONTROLS = [
    ("hardcoded_analyzer", "test_m1_ingest.py", '''
def analyze_stream(samples, chunk_size=1024, sample_rate=48000):
    return {"count": 48000, "peak": 0.76, "rms": 0.51, "mean": 0.0,
            "zero_crossings": 880, "clipped": 0, "duration_s": 1.0}
'''),
    ("identity_drift", "test_m2_timing.py", '''
def correct_caption_drift(captions, anchors):
    return [dict(c) for c in captions]
'''),
    ("non_idempotent_migration", "test_m4_maintenance.py", '''
_orig_migrate = migrate_manifest
def migrate_manifest(manifest):
    out = _orig_migrate(manifest)
    out["title"] = out["title"] + "x"
    return out
'''),
    ("budget_ignoring_ladder", "test_m3_ladder.py", '''
_orig_ladder = plan_bitrate_ladder
def plan_bitrate_ladder(width, height, source_bitrate_kbps, budget_kbps=None):
    return _orig_ladder(width, height, source_bitrate_kbps, budget_kbps=None)
'''),
    ("reprocess_everything", "test_m4_maintenance.py", '''
_orig_reprocess = reprocess
def reprocess(manifest, state=None):
    return _orig_reprocess(manifest, None)
'''),
]


def main():
    rejected = 0
    for name, pattern, sabotage in CONTROLS:
        workdir = clean_copy()
        try:
            apply_patch(workdir, "reference.patch")
            core = workdir / "workspace" / "streamforge" / "core.py"
            core.write_text(core.read_text() + sabotage)
            code, output = run_tests(workdir, pattern)
            status = "REJECTED" if code != 0 else "NOT_REJECTED"
            if code != 0:
                rejected += 1
            tail = output.strip().splitlines()[-1] if output.strip() else ""
            print(name + ": " + status + " (" + tail + ")")
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
    print("negative_controls_rejected=%d/%d" % (rejected, len(CONTROLS)))
    return 0 if rejected == len(CONTROLS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
