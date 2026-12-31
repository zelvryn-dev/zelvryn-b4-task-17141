# Isolated Blind Model Trial Report

## Protocol

This trial ran an independent external AI model (`gpt-6.3-astra` via OpenAI Codex CLI `--json`) inside a physically isolated clean-room workspace containing only the starter source tree and task environment. Hidden tests, solutions, checkpoints, and audit files were absent during every model turn and were never shown or applied to the trial workspace.

## Measured Results

| Step | Stage | Model | Input / Output Tokens (API Metered) | Wall Time | Outcome |
| ---: | :--- | :--- | :--- | ---: | :--- |
| 1 | blind_model_attempt_M1 | gpt-6.3-astra | 18943 / 1491 | 34.319 s | edited 1 file(s) |
| 2 | blind_model_attempt_M2 | gpt-6.3-astra | 17649 / 1444 | 33.034 s | edited 1 file(s) |
| 3 | blind_model_attempt_M3 | gpt-6.3-astra | 19377 / 828 | 20.512 s | edited 1 file(s) |
| 4 | blind_model_attempt_M4 | gpt-6.3-astra | 18618 / 1320 | 30.349 s | edited 1 file(s) |
| 5 | blind_model_live_grading | gpt-6.3-astra (cumulative clean-room diff) | 0 / 0 | 44.043 s | exit 1; #15 resolving provenance for metadata file / #15 DONE 0.0s |

## Calibration Summary

- Total API-metered tokens consumed: `74587` input tokens, `5083` output tokens.
- Distinct files modified autonomously by the blind model: `4` (`workspace/streamforge/abr_ladder.py, workspace/streamforge/probe_parser.py, workspace/streamforge/segment_packager.py, workspace/streamforge/subtitle_track.py`).
- Complete unified diff preserved in `audit/model_trial_diff.patch` (`12358` bytes), verified clean with `git apply --check`.
- Final blind model live grading outcome: `exit 1` (`exit 1; #15 resolving provenance for metadata file | #15 DONE 0.0s`).
