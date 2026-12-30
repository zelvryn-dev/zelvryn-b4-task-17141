"""Checkpoint replay: apply the reference in a clean copy and run
each milestone test module, recording real durations.
"""
import datetime
import json
import os
import pathlib
import shutil
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import ROOT, apply_patch, clean_copy, run_tests

MILESTONES = [
    ("M1", "test_m1_ingest.py"),
    ("M2", "test_m2_timing.py"),
    ("M3", "test_m3_ladder.py"),
    ("M4", "test_m4_maintenance.py"),
]


def main():
    workdir = clean_copy()
    entries = []
    try:
        apply_patch(workdir, "reference.patch")
        for milestone, pattern in MILESTONES:
            started = time.perf_counter()
            code, output = run_tests(workdir, pattern)
            elapsed = round(time.perf_counter() - started, 3)
            ran = ""
            for line in output.splitlines():
                if line.startswith("Ran "):
                    ran = line
            entries.append({
                "milestone": milestone, "tests": pattern,
                "passed": code == 0, "elapsed_s": elapsed, "summary": ran,
                "timestamp_utc": datetime.datetime.now(
                    datetime.timezone.utc).isoformat(),
                "checkpoint": "checkpoints/" + milestone.lower(),
            })
            print(milestone + " replay passed=" + str(code == 0)
                  + " elapsed_s=" + str(elapsed) + " " + ran)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    report = {"seed": 17141, "milestones": entries,
              "all_passed": all(e["passed"] for e in entries)}
    out = pathlib.Path(os.environ.get(
        "MILESTONES_REPORT", str(ROOT / "audit" / "milestones_report.json")))
    out.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
