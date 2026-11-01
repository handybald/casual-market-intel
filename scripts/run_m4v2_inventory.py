#!/usr/bin/env python3
"""M4-v2 outcome-free inventory -- command line (methodology §AE, §AH).

  real --authorization PATH   run the inventory on the bound snapshot; refused unless the committed inventory
                              execution authorization passes every check (none exists)
There is no default action and no synthetic mode; synthetic runs are test-only.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.research.m4v2_inventory import frozen as F           # noqa: E402
from src.research.m4v2_inventory.runner import run_real_inventory  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    real = sub.add_parser("real")
    real.add_argument("--authorization", required=True)
    args = ap.parse_args(argv)
    if args.cmd != "real":
        ap.print_help()
        return 2
    res = run_real_inventory(REPO / F.REAL_OUTPUT_DIR, args.authorization, REPO)
    print(f"{res.status} {' '.join(res.reasons)}".rstrip(), file=sys.stderr if res.status == "REFUSED" else sys.stdout)
    return {"GO-ELIGIBLE": 0, "NO GO": 10, "STOP-INTEGRITY": 11, "REFUSED": 3}.get(res.status, 12)


if __name__ == "__main__":
    sys.exit(main())
