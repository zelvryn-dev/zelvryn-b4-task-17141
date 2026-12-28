#!/bin/sh
# Apply the reference implementation to the workspace.
set -eu
ROOT=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
patch -p1 < solution/reference.patch
