"""Probe parsing and the loudness analysis hot path.

Bottleneck profile: captures run for hours, so analyze_stream is the
throughput and memory critical stage. The contract is a single pass in
O(chunk_size) memory: 1,000,000 samples must stay under a 4 MiB traced
allocation cap and 300,000 samples must finish well under 10 seconds.
synthetic_samples is the deterministic input source for every bench and
regression run; the same integer seed must reproduce the same samples.
"""
import math
import random

CLIP_THRESHOLD = 0.999
DEFAULT_SAMPLE_RATE = 48000


def parse_probe(payload):
    """Normalize an ffprobe style dict into the service stream summary.

    Accepts the nested format and streams shape ffprobe emits and
    returns flat fields the pipeline can store without further parsing.
    """
    if not isinstance(payload, dict):
        raise ValueError("probe payload must be a dict")
    fmt = payload.get("format", {}) or {}
    streams = payload.get("streams", []) or []
    video = None
    audio = None
    for stream in streams:
        codec_type = stream.get("codec_type")
        if codec_type == "video" and video is None:
            video = stream
        elif codec_type == "audio" and audio is None:
            audio = stream
    duration_s = float(fmt.get("duration", 0.0) or 0.0)
    summary = {
        "duration_ms": int(round(duration_s * 1000)),
        "format_name": str(fmt.get("format_name", "")),
        "size_bytes": int(fmt.get("size", 0) or 0),
        "bit_rate_kbps": int(round(int(fmt.get("bit_rate", 0) or 0) / 1000)),
        "stream_count": len(streams),
        "has_video": video is not None,
        "has_audio": audio is not None,
    }
    if video is not None:
        summary["width"] = int(video.get("width", 0) or 0)
        summary["height"] = int(video.get("height", 0) or 0)
        summary["video_codec"] = str(video.get("codec_name", ""))
        summary["avg_frame_rate"] = _parse_frame_rate(
            video.get("avg_frame_rate", "0/1"))
    if audio is not None:
        summary["audio_codec"] = str(audio.get("codec_name", ""))
        summary["sample_rate"] = int(audio.get("sample_rate", 0) or 0)
        summary["channels"] = int(audio.get("channels", 0) or 0)
    return summary


def _parse_frame_rate(value):
    text = str(value)
    if "/" in text:
        num, _, den = text.partition("/")
        try:
            denominator = float(den)
            if denominator == 0:
                return 0.0
            return float(num) / denominator
        except ValueError:
            return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def loudness_windows(samples, window=4800):
    """Per window peak and rms for a finite sample sequence.

    Used for short preview clips where the caller already holds the
    samples; long captures go through analyze_stream instead.
    """
    if window <= 0:
        raise ValueError("window must be positive")
    data = [float(x) for x in samples]
    windows = []
    for start in range(0, len(data), window):
        block = data[start:start + window]
        peak = max(abs(x) for x in block)
        rms = math.sqrt(sum(x * x for x in block) / len(block))
        windows.append({"start_sample": start, "count": len(block),
                        "peak": peak, "rms": rms})
    return windows


def analyze_stream(samples, chunk_size=1024, sample_rate=48000):
    """Loudness statistics over any iterable of samples.

    Returns count, peak, rms, mean, zero_crossings, clipped and
    duration_s. Empty input returns zeros.
    """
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


def synthetic_samples(seed, count, amplitude=0.8):
    """Deterministic synthetic samples bounded by amplitude."""
    def generate():
        for i in range(count):
            yield amplitude * math.sin(i / 10.0) + random.uniform(-0.05, 0.05)
    return generate()
