#!/bin/sh
# Full verification, local sandbox first, Docker optional.
# Usage: sh audit/verify_all.sh
# Set VERIFY_DOCKER=1 to also run the compose verify service when a
# Docker daemon is available. Local runs need only python3 and patch.
set -u
ROOT=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
FAIL=0

run_variant() {
  name=$1
  patch_file=$2
  expect=$3
  work="$TMP/$name"
  mkdir -p "$work"
  cp -r workspace tests solution "$work/"
  if [ -n "$patch_file" ]; then
    (cd "$work" && patch -p1 < "solution/$patch_file" > /dev/null) || FAIL=1
  fi
  if (cd "$work" && python3 -m unittest discover -s tests > "$TMP/$name.log" 2>&1); then
    result=pass
  else
    result=fail
  fi
  tail -n 3 "$TMP/$name.log"
  echo "$name result=$result expected=$expect"
  if [ "$result" != "$expect" ]; then FAIL=1; fi
}

echo "== nop baseline must fail =="
run_variant nop "" fail
echo "== reference must pass =="
run_variant oracle reference.patch pass
echo "== alt_impl must pass =="
run_variant alt alt_impl.patch pass
echo "== negative controls =="
python3 audit/run_negative_controls.py || FAIL=1
echo "== mutation testing =="
MUTATION_REPORT="$TMP/mutation_report.json" python3 audit/run_mutants.py || FAIL=1
echo "== milestone checkpoint replay =="
MILESTONES_REPORT="$TMP/milestones_report.json" python3 audit/run_milestones.py || FAIL=1
echo "== compliance scan =="
COMPLIANCE_OUT_DIR="$TMP/compliance" python3 audit/scan_compliance.py || FAIL=1
echo "== static compose and dockerfile checks =="
grep -q "postgres:16-alpine" docker-compose.yml || FAIL=1
grep -q "service_healthy" docker-compose.yml || FAIL=1
grep -q "pg_isready" docker-compose.yml || FAIL=1
test -f db/init/001_schema.sql || FAIL=1
test -f db/init/002_seed.sql || FAIL=1
if grep -qE "tests/|solution/|checkpoints/" Dockerfile; then FAIL=1; fi
grep -q "python:3.12.7-slim-bookworm" Dockerfile || FAIL=1
echo "static checks done"
echo "== bench smoke =="
(cd "$TMP/oracle/workspace" && python3 bench.py 200000 17141) || FAIL=1
if [ -f audit/SHA256SUMS ]; then
  echo "== sha256 manifest =="
  sha256sum -c audit/SHA256SUMS > "$TMP/sha.log" 2>&1 || FAIL=1
  tail -n 2 "$TMP/sha.log"
fi
if [ "${VERIFY_DOCKER:-0}" = "1" ]; then
  echo "== docker compose verify =="
  docker compose run --rm verify || FAIL=1
fi
if [ "$FAIL" = "0" ]; then
  echo "VERIFY_ALL_PASS"
else
  echo "VERIFY_ALL_FAIL"
fi
exit "$FAIL"
