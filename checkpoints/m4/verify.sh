#!/bin/sh
# Checkpoint m4 verification without swallowing the exit code.
set -u
export PYTHONDONTWRITEBYTECODE=1
ROOT=$(CDPATH= cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
if python3 -B -m unittest discover -s tests -p test_m4_maintenance.py > "$TMP" 2>&1; then
  tail -n 3 "$TMP"
  echo "checkpoint m4 passed"
  exit 0
else
  tail -n 20 "$TMP"
  echo "checkpoint m4 failed"
  exit 1
fi
