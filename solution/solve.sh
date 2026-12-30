#!/bin/sh
# Apply a solution patch to the workspace. Default is the reference
# implementation; set ALT=1 for the alternative implementation.
set -eu
ROOT=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
if [ "${ALT:-0}" = "1" ]; then
  patch -p1 < solution/alt_impl.patch
else
  patch -p1 < solution/reference.patch
fi
