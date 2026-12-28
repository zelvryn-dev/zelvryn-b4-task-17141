"""StreamForge public API."""
from .core import (
    analyze_stream,
    build_keyframe_index,
    correct_caption_drift,
    migrate_manifest,
    normalize_segments,
    plan_bitrate_ladder,
    plan_contact_sheet,
    regression_guard,
    reprocess,
    run_pipeline,
    synthetic_samples,
)

__all__ = [
    "analyze_stream", "build_keyframe_index", "correct_caption_drift",
    "migrate_manifest", "normalize_segments", "plan_bitrate_ladder",
    "plan_contact_sheet", "regression_guard", "reprocess",
    "run_pipeline", "synthetic_samples",
]
