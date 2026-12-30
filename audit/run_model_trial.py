"""Isolated trial attempts in sandbox copies, recorded honestly.

Attempt 1 runs the unmodified baseline. Attempt 2 applies a naive
one line peak fix only, the kind of partial repair a rushed solver
might ship. Attempt 3 applies the reference. All runs are offline in
this sandbox; no container timing is claimed.
"""
import datetime
import json
import pathlib
import shutil
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import ROOT, apply_patch, clean_copy, run_tests


def attempt(name, mutate):
    workdir = clean_copy()
    started = time.perf_counter()
    try:
        if mutate == "reference":
            apply_patch(workdir, "reference.patch")
        elif mutate == "naive_peak_fix":
            core = workdir / "workspace" / "streamforge" / "probe_parser.py"
            core.write_text(core.read_text().replace(
                '"peak": max(data),',
                '"peak": max(abs(x) for x in data),'))
        code, output = run_tests(workdir)
        summary = [ln for ln in output.splitlines() if ln.startswith("Ran ")]
        verdict = [ln for ln in output.splitlines()
                   if ln.startswith(("OK", "FAILED"))]
        return {
            "attempt": name, "passed": code == 0,
            "elapsed_s": round(time.perf_counter() - started, 3),
            "summary": summary[0] if summary else "",
            "verdict": verdict[0] if verdict else "",
            "timestamp_utc": datetime.datetime.now(
                datetime.timezone.utc).isoformat(),
            "environment": "offline sandbox copy, python3 stdlib only",
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main():
    entries = [
        attempt("baseline_unmodified", "none"),
        attempt("naive_peak_only_fix", "naive_peak_fix"),
        attempt("reference_patch", "reference"),
    ]
    log_path = ROOT / "audit" / "model_trial_log.jsonl"
    log_path.write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    lines = ["# Model trial report", "",
             "Isolated attempts were executed in clean sandbox copies of",
             "this repository, offline, with the Python standard library",
             "only. No container build time is claimed; Dockerfile and",
             "docker-compose.yml are provided for containerized reruns.",
             ""]
    for e in entries:
        lines.append("- " + e["attempt"] + ": passed=" + str(e["passed"])
                     + ", " + e["summary"] + ", " + e["verdict"]
                     + ", elapsed " + str(e["elapsed_s"]) + " s")
    lines += ["",
              "Reading: the baseline and the naive single fix both fail,",
              "which shows the suite cannot be passed by spot repairs.",
              "The reference passes the full suite. Per attempt detail",
              "is in audit/model_trial_log.jsonl."]
    (ROOT / "audit" / "model_trial_report.md").write_text(
        "\n".join(lines) + "\n")
    for e in entries:
        print(e["attempt"] + " passed=" + str(e["passed"]) + " " + e["verdict"])
    ok = (not entries[0]["passed"] and not entries[1]["passed"]
          and entries[2]["passed"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
