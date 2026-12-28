"""StreamForge baseline. Known incomplete: see instruction.md milestones."""
import hashlib
import json
import math
import random


def analyze_stream(samples, chunk_size=1024, sample_rate=48000):
    data = list(samples)
    if not data:
        return {"count": 0, "peak": 0.0, "rms": 0.0, "mean": 0.0,
                "zero_crossings": 0, "clipped": 0, "duration_s": 0.0}
    crossings = 0
    for start in range(0, len(data), chunk_size):
        block = data[start:start + chunk_size]
        for a, b in zip(block, block[1:]):
            if a * b < 0:
                crossings += 1
    return {
        "count": len(data),
        "peak": max(data),
        "rms": sum(abs(x) for x in data) / len(data),
        "mean": sum(data) / len(data),
        "zero_crossings": crossings,
        "clipped": sum(1 for x in data if x > 1.0),
        "duration_s": len(data) / sample_rate,
    }


def normalize_segments(segments):
    kept = [dict(s) for s in segments]
    kept.sort(key=lambda s: s["start_ms"])
    total = 0
    if kept:
        total = kept[-1]["end_ms"] - kept[0]["start_ms"]
    return {"segments": kept, "gaps": [], "total_duration_ms": total}


def correct_caption_drift(captions, anchors):
    return [dict(c) for c in captions]


def build_keyframe_index(frames, max_interval_ms=2000, scene_threshold=0.8):
    return [int(f["pts_ms"]) for f in frames]


def plan_bitrate_ladder(width, height, source_bitrate_kbps, budget_kbps=None):
    return [{"width": int(width), "height": int(height),
             "bitrate_kbps": int(source_bitrate_kbps)}]


def plan_contact_sheet(duration_ms, count, thumb_width=320, thumb_height=180):
    stamps = [int(duration_ms * i / count) for i in range(count)]
    cols = int(math.ceil(math.sqrt(count)))
    rows = int(math.ceil(count / cols))
    return {"timestamps_ms": stamps, "cols": cols, "rows": rows,
            "thumb_width": thumb_width, "thumb_height": thumb_height,
            "sheet_width": cols * thumb_width,
            "sheet_height": rows * thumb_height}


def migrate_manifest(manifest):
    out = dict(manifest)
    out["version"] = 3
    out.setdefault("captions", [])
    out.setdefault("ladder", [])
    out.setdefault("keyframes", [])
    out["checksum"] = hashlib.sha256(
        json.dumps(out, sort_keys=True, default=str).encode()).hexdigest()
    return out


def reprocess(manifest, state=None):
    results = []
    done = []
    for seg in manifest.get("segments", []):
        results.append({"id": seg["id"], "status": "processed",
                        "duration_ms": int(seg.get("end_ms", 0)) - int(seg.get("start_ms", 0)),
                        "checksum": hashlib.sha256(str(seg["id"]).encode()).hexdigest()})
        done.append(seg["id"])
    return {"results": results, "skipped": 0,
            "state": {"done": done, "version": 3}}


def regression_guard(baseline, current, tolerances):
    return {"passed": True, "regressions": []}


def synthetic_samples(seed, count, amplitude=0.8):
    def generate():
        for i in range(count):
            yield amplitude * math.sin(i / 10.0) + random.uniform(-0.05, 0.05)
    return generate()


def run_pipeline(seed=17141):
    stats = analyze_stream(synthetic_samples(seed, 48000))
    manifest = migrate_manifest({"version": 1, "title": "seeded demo",
                                 "segments": []})
    first = reprocess(manifest)
    return {"seed": int(seed), "stats": stats,
            "segments": normalize_segments([]), "captions": [],
            "keyframes": [], "ladder": plan_bitrate_ladder(1920, 1080, 8000),
            "contact_sheet": plan_contact_sheet(9000, 9),
            "manifest": manifest, "reprocess_first": first,
            "reprocess_second": reprocess(manifest, first["state"]),
            "guard": regression_guard({}, {}, {})}
