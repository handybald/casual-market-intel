#!/usr/bin/env python3
"""M4-I2-C2 timestamp-only market-data coverage audit -- command line (POST-INVENTORY DIAGNOSTIC).

Two separated modes; there is NO default mode:

  synthetic  --fixture-root DIR --out DIR
             Fixture tree OUTSIDE the repository (same relative layout as the real inputs).

  real       --authorization FILE --out DIR
             Disabled unless a SEPARATE, committed `m4_timestamp_audit_authorization` record accepts
             it (the M4-I2-B inventory authorization is refused). Reads only timestamp_utc and symbol.

Exit codes: 0 COMPLETE | 11 INCONSISTENT (published; disagrees with the frozen inventory bar status)
            20 STOP-INTEGRITY (failed manifest published) | 30 EXECUTION-FAILED (nothing published)
            3 REFUSED (nothing read or published) | 2 usage error / no mode.
Importing this module runs nothing.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="M4-I2-C2 timestamp-only coverage audit (post-inventory diagnostic)")
    sub = p.add_subparsers(dest="mode")
    syn = sub.add_parser("synthetic", help="run on a synthetic fixture tree outside the repository")
    syn.add_argument("--fixture-root", type=Path, required=True)
    syn.add_argument("--out", type=Path, required=True)
    real = sub.add_parser("real", help="run on real timestamps (requires a separate committed audit authorization)")
    real.add_argument("--authorization", type=Path, default=None)
    real.add_argument("--out", type=Path, required=True)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.mode is None:
        build_parser().print_help(sys.stderr)
        print("refusing to run: choose 'synthetic' or 'real' explicitly; there is no default", file=sys.stderr)
        return 2
    from src.research.coverage_audit import run_real_audit, run_synthetic_audit
    from src.research.coverage_audit.contract import EXIT_CODES
    result = (run_synthetic_audit(args.fixture_root, args.out) if args.mode == "synthetic"
              else run_real_audit(args.out, args.authorization))
    stream = sys.stdout if result.status in ("COMPLETE", "INCONSISTENT") else sys.stderr
    print(f"status: {result.status}", file=stream)
    for r in result.reasons:
        print(f"  reason: {r}", file=stream)
    return EXIT_CODES.get(result.status, 30)


if __name__ == "__main__":
    sys.exit(main())
