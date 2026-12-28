"""CLI entry: python3 -m streamforge [seed] prints pipeline JSON."""
import json
import sys
import time

from .core import run_pipeline


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    seed = int(args[0]) if args else 17141
    started = time.perf_counter()
    result = run_pipeline(seed)
    result["elapsed_s"] = round(time.perf_counter() - started, 6)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
