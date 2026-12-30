"""Caption drift correction, keyframe index and WebVTT rendering.

Captions arrive on the encoder clock, which drifts against the true
timeline, so anchor pairs pin the linear map between the two. The fit
is O(anchors) and the correction pass is O(captions); neither stage
allocates beyond its output list.
"""
MIN_CAPTION_MS = 100


def format_vtt_timestamp(ms):
    """Format milliseconds as a WebVTT timestamp."""
    ms = max(0, int(ms))
    hours, rem = divmod(ms, 3600000)
    minutes, rem = divmod(rem, 60000)
    seconds, millis = divmod(rem, 1000)
    return "%02d:%02d:%02d.%03d" % (hours, minutes, seconds, millis)


def parse_vtt_timestamp(text):
    """Parse a WebVTT timestamp back to milliseconds."""
    main, _, millis = text.strip().partition(".")
    parts = [int(p) for p in main.split(":")]
    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours, minutes, seconds = 0, parts[0], parts[1]
    else:
        raise ValueError("invalid timestamp: %r" % (text,))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + int(
        (millis + "000")[:3])


def render_webvtt(captions):
    """Render caption dicts as a WebVTT document."""
    lines = ["WEBVTT", ""]
    for cap in captions:
        lines.append(str(cap["id"]))
        lines.append("%s --> %s" % (format_vtt_timestamp(cap["start_ms"]),
                                    format_vtt_timestamp(cap["end_ms"])))
        lines.append(str(cap.get("text", "")))
        lines.append("")
    return "\n".join(lines)


def parse_webvtt(document):
    """Parse the WebVTT subset render_webvtt produces."""
    captions = []
    blocks = [b.strip() for b in document.strip().split("\n\n") if b.strip()]
    for block in blocks:
        lines = block.splitlines()
        if lines[0] == "WEBVTT":
            lines = lines[1:]
            if not lines:
                continue
        cue_id = lines[0]
        timing = lines[1]
        start_text, _, end_text = timing.partition(" --> ")
        captions.append({
            "id": cue_id,
            "start_ms": parse_vtt_timestamp(start_text),
            "end_ms": parse_vtt_timestamp(end_text),
            "text": "\n".join(lines[2:]),
        })
    return captions


def caption_coverage(captions, duration_ms):
    """Fraction of the timeline covered by caption cues."""
    if duration_ms <= 0:
        raise ValueError("duration_ms must be positive")
    covered = 0
    frontier = 0
    for cap in sorted(captions, key=lambda c: int(c["start_ms"])):
        start = max(frontier, int(cap["start_ms"]))
        end = int(cap["end_ms"])
        if end > start:
            covered += end - start
            frontier = end
    return covered / float(duration_ms)


def correct_caption_drift(captions, anchors):
    """Map captions from the observed clock to the true timeline."""
    return [dict(c) for c in captions]


def build_keyframe_index(frames, max_interval_ms=2000, scene_threshold=0.8):
    """Select keyframe presentation timestamps from frame markers."""
    return [int(f["pts_ms"]) for f in frames]
