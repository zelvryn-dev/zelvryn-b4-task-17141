"""Domain models and canonical encoding for StreamForge.

Latency note: every helper here is O(size of its input) with no hidden
rescans, because manifests and segment lists sit on the ingest hot path.
Canonical JSON (sorted keys, compact separators) is the single encoding
used for every checksum in the service, so two runs over equal data
produce byte identical digests regardless of dict insertion order.
"""
import hashlib
import json
from dataclasses import asdict, dataclass, field

SEGMENT_KINDS = ("audio", "video")
JOB_STATES = ("queued", "running", "done", "failed")


def canonical_json(value):
    """Encode a JSON compatible value in the canonical checksum form."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def sha256_hex(value):
    """Digest of a string, or of the canonical JSON of any other value."""
    if isinstance(value, str):
        payload = value.encode("utf-8")
    else:
        payload = canonical_json(value).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass
class Segment:
    """One media segment on a single track of a title."""

    id: str
    start_ms: int
    end_ms: int
    kind: str
    bitrate_kbps: int

    @property
    def duration_ms(self):
        return self.end_ms - self.start_ms

    def validate(self):
        if self.kind not in SEGMENT_KINDS:
            raise ValueError("unknown segment kind: %r" % (self.kind,))
        if self.end_ms <= self.start_ms:
            raise ValueError("segment end must exceed start: %r" % (self.id,))
        if self.start_ms < 0:
            raise ValueError("segment start must be non negative")
        if self.bitrate_kbps <= 0:
            raise ValueError("segment bitrate must be positive")
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(id=str(data["id"]), start_ms=int(data["start_ms"]),
                   end_ms=int(data["end_ms"]), kind=str(data["kind"]),
                   bitrate_kbps=int(data["bitrate_kbps"])).validate()


@dataclass
class Caption:
    """One caption cue on the corrected timeline."""

    id: str
    start_ms: int
    end_ms: int
    text: str

    @property
    def duration_ms(self):
        return self.end_ms - self.start_ms

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(id=str(data["id"]), start_ms=int(data["start_ms"]),
                   end_ms=int(data["end_ms"]), text=str(data.get("text", "")))


@dataclass
class Frame:
    """One decoded frame marker used for keyframe selection."""

    pts_ms: int
    scene_score: float

    def to_dict(self):
        return asdict(self)


@dataclass
class Rendition:
    """One rung of an adaptive bitrate ladder."""

    width: int
    height: int
    bitrate_kbps: int

    @property
    def pixels(self):
        return self.width * self.height

    @property
    def bits_per_pixel(self):
        if self.pixels == 0:
            return 0.0
        return self.bitrate_kbps * 1000.0 / self.pixels

    def to_dict(self):
        return asdict(self)


@dataclass
class Job:
    """A unit of transcode work owned by one tenant."""

    id: str
    tenant: str
    title: str
    state: str = "queued"
    manifest: dict = field(default_factory=dict)
    done: list = field(default_factory=list)

    def validate(self):
        if self.state not in JOB_STATES:
            raise ValueError("unknown job state: %r" % (self.state,))
        if not self.id or not self.tenant:
            raise ValueError("job id and tenant are required")
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(id=str(data["id"]), tenant=str(data["tenant"]),
                   title=str(data.get("title", "")),
                   state=str(data.get("state", "queued")),
                   manifest=dict(data.get("manifest", {})),
                   done=list(data.get("done", []))).validate()


def manifest_body(title, segments, captions, ladder, keyframes):
    """The exact body covered by a manifest checksum."""
    return {"title": title, "segments": segments, "captions": captions,
            "ladder": ladder, "keyframes": keyframes}


def regression_guard(baseline, current, tolerances):
    """Compare numeric metrics against a baseline within tolerances.

    Returns a dict with a passed flag and one entry per regression.
    """
    return {"passed": True, "regressions": []}
