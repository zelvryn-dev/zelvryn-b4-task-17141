"""Environment based service settings with deterministic defaults.

Configuration parsing is a pure function over a mapping, so tests pin
every default without touching the process environment. Numeric
settings are validated at parse time; a bad value fails fast at
startup instead of mid encode.
"""
import os

DEFAULTS = {
    "sample_rate": 48000,
    "chunk_size": 4096,
    "max_interval_ms": 2000,
    "scene_threshold": 0.8,
    "default_quota": 2,
    "database_url": "sqlite:///:memory:",
    "seed": 17141,
}


def load_settings(env=None):
    """Read STREAMFORGE_ prefixed settings over the defaults."""
    env = os.environ if env is None else env
    settings = dict(DEFAULTS)
    for key in ("sample_rate", "chunk_size", "max_interval_ms",
                "default_quota", "seed"):
        raw = env.get("STREAMFORGE_" + key.upper())
        if raw is not None:
            settings[key] = int(raw)
    raw = env.get("STREAMFORGE_SCENE_THRESHOLD")
    if raw is not None:
        settings["scene_threshold"] = float(raw)
    for key in ("database_url",):
        raw = env.get("STREAMFORGE_" + key.upper())
        if raw is not None:
            settings[key] = str(raw)
    raw = env.get("DATABASE_URL")
    if raw:
        settings["database_url"] = str(raw)
    validate_settings(settings)
    return settings


def validate_settings(settings):
    if settings["sample_rate"] <= 0:
        raise ValueError("sample_rate must be positive")
    if settings["chunk_size"] <= 0:
        raise ValueError("chunk_size must be positive")
    if settings["max_interval_ms"] <= 0:
        raise ValueError("max_interval_ms must be positive")
    if not 0.0 <= settings["scene_threshold"] <= 1.0:
        raise ValueError("scene_threshold must be within 0 and 1")
    if settings["default_quota"] <= 0:
        raise ValueError("default_quota must be positive")
    return settings
