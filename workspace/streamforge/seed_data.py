"""Deterministic fixture builders shared by pipeline and tests.

Every fixture derives from explicit constants or the caller's integer
seed, never from wall time or global random state, so pipeline output
is byte identical across runs and machines.
"""


def seed_segments():
    """Raw ingest list with a duplicate and one video gap."""
    return [
        {"id": "v2", "start_ms": 4500, "end_ms": 9000, "kind": "video",
         "bitrate_kbps": 6000},
        {"id": "v1", "start_ms": 0, "end_ms": 4000, "kind": "video",
         "bitrate_kbps": 6000},
        {"id": "v1", "start_ms": 0, "end_ms": 4000, "kind": "video",
         "bitrate_kbps": 6000},
        {"id": "a1", "start_ms": 0, "end_ms": 9000, "kind": "audio",
         "bitrate_kbps": 192},
        {"id": "a2", "start_ms": 9000, "end_ms": 12000, "kind": "audio",
         "bitrate_kbps": 192},
    ]


def seed_captions():
    """Captions on the drifting encoder clock, plus anchor pairs."""
    captions = [
        {"id": "c1", "start_ms": 1020, "end_ms": 2040, "text": "one"},
        {"id": "c2", "start_ms": 3060, "end_ms": 4080, "text": "two"},
    ]
    anchors = [(0, 0), (10200, 10000)]
    return captions, anchors


def seed_frames():
    """Frame markers every 500 ms with a scene cut at 3500 ms."""
    return [{"pts_ms": i * 500,
             "scene_score": 0.9 if i == 7 else 0.1} for i in range(19)]


def seed_probe_payload():
    """ffprobe shaped payload for the seeded demo title."""
    return {
        "format": {"duration": "9.0", "format_name": "mov,mp4",
                   "size": "6750000", "bit_rate": "6000000"},
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 1920,
             "height": 1080, "avg_frame_rate": "30/1"},
            {"codec_type": "audio", "codec_name": "aac",
             "sample_rate": "48000", "channels": 2},
        ],
    }


def seed_manifest_v2(captions, ladder, keyframes):
    """Version 2 manifest carrying the corrected milestone outputs."""
    return {
        "version": 2,
        "title": "seeded demo",
        "segments": [
            {"id": "v1", "start_ms": 0, "end_ms": 4000, "kind": "video",
             "bitrate_kbps": 6000},
            {"id": "v2", "start_ms": 4500, "end_ms": 9000, "kind": "video",
             "bitrate_kbps": 6000},
        ],
        "captions": captions,
        "ladder": ladder,
        "keyframes": keyframes,
    }
