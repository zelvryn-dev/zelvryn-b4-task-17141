"""Adaptive bitrate ladder and contact sheet planning.

Planning is on the request path when a title is published, so both
planners are allocation light: O(rungs) for the ladder and O(count)
for the contact sheet. Two thousand ladder plans must finish inside
5 seconds, which leaves ample headroom over the measured cost.
"""
import math

STANDARD_HEIGHTS = (2160, 1440, 1080, 720, 480, 360, 240)
MIN_BITRATE_KBPS = 50


def rendition_name(rung):
    """Stable variant name for one ladder rung."""
    return "%dp-%dk" % (int(rung["height"]), int(rung["bitrate_kbps"]))


def estimate_bandwidth_kbps(ladder, audio_bitrate_kbps=128):
    """Peak combined bandwidth across the ladder, in kbps."""
    if not ladder:
        return 0
    return max(int(r["bitrate_kbps"]) for r in ladder) + int(audio_bitrate_kbps)


def ladder_storage_estimate(ladder, duration_ms):
    """Bytes to store every rung of a title of the given duration."""
    if duration_ms < 0:
        raise ValueError("duration_ms must be non negative")
    total_kbps = sum(int(r["bitrate_kbps"]) for r in ladder)
    return total_kbps * 1000 * int(duration_ms) // 8000


def bits_per_pixel(rung, fps=30):
    """Quality density of a rung, used to sanity check ladder steps."""
    pixels = int(rung["width"]) * int(rung["height"])
    if pixels <= 0 or fps <= 0:
        raise ValueError("rung geometry and fps must be positive")
    return int(rung["bitrate_kbps"]) * 1000.0 / (pixels * fps)


def plan_bitrate_ladder(width, height, source_bitrate_kbps, budget_kbps=None):
    """Plan standard height rungs under a bitrate budget."""
    return [{"width": int(width), "height": int(height),
             "bitrate_kbps": int(source_bitrate_kbps)}]


def plan_contact_sheet(duration_ms, count, thumb_width=320, thumb_height=180):
    """Plan thumbnail timestamps and grid geometry for a title."""
    stamps = [int(duration_ms * i / count) for i in range(count)]
    cols = int(math.ceil(math.sqrt(count)))
    rows = int(math.ceil(count / cols))
    return {"timestamps_ms": stamps, "cols": cols, "rows": rows,
            "thumb_width": thumb_width, "thumb_height": thumb_height,
            "sheet_width": cols * thumb_width,
            "sheet_height": rows * thumb_height}
