"""Shared helpers for audit scripts: clean copies and test runs."""
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def clean_copy():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="streamforge-audit-"))
    for name in ("workspace", "tests", "solution"):
        shutil.copytree(ROOT / name, tmp / name)
    return tmp


def apply_patch(workdir, patch_name):
    patch = (workdir / "solution" / patch_name).read_bytes()
    proc = subprocess.run(["patch", "-p1"], cwd=workdir, input=patch,
                          capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError("patch failed: " + proc.stdout.decode()
                           + proc.stderr.decode())


def run_tests(workdir, pattern=None):
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
    if pattern:
        cmd += ["-p", pattern]
    proc = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True,
                          timeout=600)
    return proc.returncode, proc.stdout + proc.stderr
