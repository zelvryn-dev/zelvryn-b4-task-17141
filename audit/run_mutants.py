"""Real mutation testing against the behavior suite.

Each mutant is a semantic edit to one reference module, executed in a
clean copy against the milestone test module that covers the mutated
contract. A mutant is detected when that module fails. The report path
can be redirected with the MUTATION_REPORT environment variable so
verify_all.sh does not rewrite tracked audit output.
"""
import json
import os
import pathlib
import shutil
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import ROOT, apply_patch, clean_copy, run_tests

MUTANTS = [
    ("peak_ignores_negative", "test_m1_ingest.py",
     [("if mag > peak:", "if x > peak:")]),
    ("rms_without_sqrt", "test_m1_ingest.py",
     [("math.sqrt(squares / count)", "squares / count")]),
    ("clip_threshold_wrong", "test_m1_ingest.py",
     [("mag >= CLIP_THRESHOLD", "mag > 1.0")]),
    ("crossing_sign_flipped", "test_m1_ingest.py",
     [("prev * x < 0", "prev * x > 0")]),
    ("mean_off_by_one", "test_m1_ingest.py",
     [("total / count", "total / (count + 1)")]),
    ("duration_halved", "test_m1_ingest.py",
     [("count / sample_rate", "count / (sample_rate * 2)")]),
    ("dedupe_removed", "test_m1_ingest.py",
     [("if sid in seen:", "if False:")]),
    ("gap_comparison_flipped", "test_m1_ingest.py",
     [('seg["start_ms"] > frontier[kind]', 'seg["start_ms"] < frontier[kind]')]),
    ("segment_sort_reversed", "test_m1_ingest.py",
     [('kept.sort(key=lambda s: (s["start_ms"], s["kind"], str(s["id"])))',
       'kept.sort(key=lambda s: (s["start_ms"], s["kind"], str(s["id"])), reverse=True)')]),
    ("range_validation_weakened", "test_m1_ingest.py",
     [("if end <= start:", "if end < start:")]),
    ("seed_ignored", "test_m1_ingest.py",
     [("rng = random.Random(int(seed))", "rng = random.Random(0)")]),
    ("drift_slope_sign", "test_m2_timing.py",
     [("slope = (n * sxy - sx * sy) / denom",
       "slope = (n * sxy + sx * sy) / denom")]),
    ("drift_intercept_sign", "test_m2_timing.py",
     [("intercept = (sy - slope * sx) / n",
       "intercept = (sy + slope * sx) / n")]),
    ("single_anchor_shift_sign", "test_m2_timing.py",
     [("pairs[0][1] - pairs[0][0]", "pairs[0][1] + pairs[0][0]")]),
    ("min_caption_duration", "test_m2_timing.py",
     [("end < start + 100", "end < start + 10"),
      ("end = start + 100", "end = start + 10")]),
    ("monotonic_guard_removed", "test_m2_timing.py",
     [("if prev_start is not None and start < prev_start:", "if False:")]),
    ("scene_cut_ignored", "test_m2_timing.py",
     [("score >= scene_threshold", "score > 1.0")]),
    ("keyframe_interval_doubled", "test_m2_timing.py",
     [("pts - last >= max_interval_ms", "pts - last > max_interval_ms * 2")]),
    ("drift_output_offset", "test_m2_timing.py",
     [('int(round(slope * float(cap["start_ms"]) + intercept))',
       'int(round(slope * float(cap["start_ms"]) + intercept)) + 1000')]),
    ("budget_cap_removed", "test_m3_ladder.py",
     [("cap = source_bitrate_kbps if budget_kbps is None else min(source_bitrate_kbps, budget_kbps)",
       "cap = source_bitrate_kbps")]),
    ("ladder_heights_inverted", "test_m3_ladder.py",
     [("heights = [h for h in STANDARD_HEIGHTS if h <= height]",
       "heights = [h for h in STANDARD_HEIGHTS if h >= height]")]),
    ("odd_rung_widths", "test_m3_ladder.py",
     [("scaled_w = max(2, scaled_w - (scaled_w % 2))",
       "scaled_w = max(2, scaled_w + 1)")]),
    ("contact_window_start_zero", "test_m3_ladder.py",
     [("lo = duration_ms * 0.05", "lo = 0")]),
    ("contact_window_end_full", "test_m3_ladder.py",
     [("hi = duration_ms * 0.95", "hi = duration_ms")]),
    ("contact_grid_single_row", "test_m3_ladder.py",
     [("cols = int(math.ceil(math.sqrt(count)))", "cols = count")]),
    ("migration_seconds_scale", "test_m4_maintenance.py",
     [("* 1000", "* 100")]),
    ("checksum_ignores_title", "test_m4_maintenance.py",
     [('"title": title, "segments"', '"title": "fixed", "segments"')]),
    ("reprocess_skip_removed", "test_m4_maintenance.py",
     [('if seg["id"] in done_set:', "if False:")]),
    ("guard_tolerance_inflated", "test_m4_maintenance.py",
     [("if abs(delta) > tol:", "if abs(delta) > tol * 100:")]),
    ("cache_ttl_never_expires", "test_service_modules.py",
     [("if self._clock() >= expires_at:", "if False:")]),
    ("cache_sadd_drops_members", "test_service_modules.py",
     [("bucket.update(str(m) for m in members)", "bucket.update([])")]),
    ("http_health_status_inverted", "test_service_modules.py",
     [("return (200 if ok else 503), {", "return (503 if ok else 200), {")]),
    ("pg_default_port_wrong", "test_service_modules.py",
     [('int(env.get("PGPORT") or 5432)', 'int(env.get("PGPORT") or 5433)')]),
]


MODULES = {
    "peak_ignores_negative": "probe_parser.py",
    "rms_without_sqrt": "probe_parser.py",
    "clip_threshold_wrong": "probe_parser.py",
    "crossing_sign_flipped": "probe_parser.py",
    "mean_off_by_one": "probe_parser.py",
    "duration_halved": "probe_parser.py",
    "seed_ignored": "probe_parser.py",
    "dedupe_removed": "segment_packager.py",
    "gap_comparison_flipped": "segment_packager.py",
    "segment_sort_reversed": "segment_packager.py",
    "range_validation_weakened": "segment_packager.py",
    "drift_slope_sign": "subtitle_track.py",
    "drift_intercept_sign": "subtitle_track.py",
    "single_anchor_shift_sign": "subtitle_track.py",
    "min_caption_duration": "subtitle_track.py",
    "monotonic_guard_removed": "subtitle_track.py",
    "scene_cut_ignored": "subtitle_track.py",
    "keyframe_interval_doubled": "subtitle_track.py",
    "drift_output_offset": "subtitle_track.py",
    "budget_cap_removed": "abr_ladder.py",
    "ladder_heights_inverted": "abr_ladder.py",
    "odd_rung_widths": "abr_ladder.py",
    "contact_window_start_zero": "abr_ladder.py",
    "contact_window_end_full": "abr_ladder.py",
    "contact_grid_single_row": "abr_ladder.py",
    "migration_seconds_scale": "job_store.py",
    "checksum_ignores_title": "job_store.py",
    "reprocess_skip_removed": "job_store.py",
    "guard_tolerance_inflated": "media_models.py",
    "cache_ttl_never_expires": "cache_store.py",
    "cache_sadd_drops_members": "cache_store.py",
    "http_health_status_inverted": "http_service.py",
    "pg_default_port_wrong": "pg_store.py",
}


def main():
    results = []
    detected = 0
    for name, pattern, edits in MUTANTS:
        workdir = clean_copy()
        started = time.perf_counter()
        try:
            apply_patch(workdir, "reference.patch")
            core = (workdir / "workspace" / "streamforge"
                    / MODULES[name])
            text = core.read_text()
            for old, new in edits:
                if old not in text:
                    raise RuntimeError("mutant anchor missing: " + name)
                text = text.replace(old, new)
            core.write_text(text)
            code, output = run_tests(workdir, pattern)
            status = "detected" if code != 0 else "survived"
            if code != 0:
                detected += 1
            elapsed = round(time.perf_counter() - started, 3)
            results.append({"mutant": name, "tests": pattern,
                            "status": status, "elapsed_s": elapsed})
            print(name + ": " + status + " in " + str(elapsed) + "s")
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
    total = len(MUTANTS)
    report = {"total_mutants": total, "detected": detected,
              "detection_rate": round(detected / total, 4) if total else 0,
              "seed": 17141, "results": results}
    out = pathlib.Path(os.environ.get(
        "MUTATION_REPORT", str(ROOT / "audit" / "mutation_report.json")))
    out.write_text(json.dumps(report, indent=2) + "\n")
    print("mutation_detection_rate=%d/%d" % (detected, total))
    return 0 if total and detected / total >= 0.85 else 1


if __name__ == "__main__":
    raise SystemExit(main())
