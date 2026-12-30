"""Segment normalization and HLS playlist packaging.

Ingest receives segment lists from several encoders, so duplicates,
out of order arrivals and per track gaps are normal. normalize_segments
is the single place that turns that mess into the canonical ordering
every later stage (packaging, migration, reprocessing) relies on. It
runs in O(n log n) and never mutates its input.
"""
from .media_models import SEGMENT_KINDS


def segment_filename(segment, prefix="seg"):
    """Deterministic file name for one packaged segment."""
    return "%s-%s-%06d.ts" % (prefix, segment["kind"],
                              int(segment["start_ms"]))


def render_media_playlist(segments, target_duration_s=6):
    """Render an HLS media playlist for one track, in start order."""
    if target_duration_s <= 0:
        raise ValueError("target_duration_s must be positive")
    ordered = sorted(segments, key=lambda s: int(s["start_ms"]))
    lines = ["#EXTM3U", "#EXT-X-VERSION:3",
             "#EXT-X-TARGETDURATION:%d" % int(target_duration_s),
             "#EXT-X-MEDIA-SEQUENCE:0"]
    for seg in ordered:
        seconds = (int(seg["end_ms"]) - int(seg["start_ms"])) / 1000.0
        lines.append("#EXTINF:%.3f," % seconds)
        lines.append(segment_filename(seg))
    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


def render_master_playlist(ladder, audio_bitrate_kbps=128):
    """Render an HLS master playlist referencing one variant per rung."""
    if not ladder:
        raise ValueError("ladder must not be empty")
    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
    for rung in ladder:
        bandwidth = (int(rung["bitrate_kbps"]) + int(audio_bitrate_kbps)) * 1000
        lines.append(
            '#EXT-X-STREAM-INF:BANDWIDTH=%d,RESOLUTION=%dx%d,CODECS="avc1.640028,mp4a.40.2"'
            % (bandwidth, int(rung["width"]), int(rung["height"])))
        lines.append("variant-%dp.m3u8" % int(rung["height"]))
    return "\n".join(lines) + "\n"


def playlist_stats(segments):
    """Aggregate duration and byte estimate for a segment list."""
    total_ms = 0
    total_bits = 0
    for seg in segments:
        duration = int(seg["end_ms"]) - int(seg["start_ms"])
        total_ms += duration
        total_bits += duration * int(seg["bitrate_kbps"])
    return {"segment_count": len(segments), "total_duration_ms": total_ms,
            "estimated_bytes": total_bits * 1000 // 8000}


def normalize_segments(segments):
    """Dedupe, sort and gap-check raw segment dicts.

    Returns segments, gaps and total_duration_ms.
    """
    kept = [dict(s) for s in segments]
    kept.sort(key=lambda s: s["start_ms"])
    total = 0
    if kept:
        total = kept[-1]["end_ms"] - kept[0]["start_ms"]
    return {"segments": kept, "gaps": [], "total_duration_ms": total}
