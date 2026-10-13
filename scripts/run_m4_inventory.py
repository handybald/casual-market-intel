#!/usr/bin/env python3
"""M4-I1 outcome-free feasibility inventory -- command line (methodology §17; amendment 01, APPROVED).

Two separated modes; there is NO default mode:

  synthetic  --fixture-root DIR --out DIR
             Runs on a fixture tree OUTSIDE the repository (the root may neither be inside the
             repository nor contain it). The configuration is read from
             DIR/config/m4_inventory_v1.yaml and validated against the frozen constants. Inputs are
             resolved symlink-free below DIR; repository data paths are additionally blocked.

  real       --authorization FILE --out DIR
             Disabled unless `authorization.authorize_real` accepts FILE (committed, approved,
             bound to the protocol, amendment, configuration hash, committed code and test
             provenance, dependency versions, data root and clean tree). The same check guards the
             Python entry point `run_real_inventory`, so the CLI is not the only gate.

Exit codes (deterministic):
  0   GO-ELIGIBLE (QQQ-INFEASIBLE panels, if any, are listed; SPY unaffected per §17.2 O)
  10  NO GO            (completed inventory; E* unsupported)
  20  STOP-INTEGRITY   (failed manifest published; no E*)
  30  EXECUTION-FAILED (unexpected error or output-publication failure; nothing published)
  3   REFUSED          (configuration / authorization / root refused; nothing read or published)
  2   usage error / no mode given
Importing this module runs nothing.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXIT_CODES = {"GO-ELIGIBLE": 0, "NO GO": 10, "STOP-INTEGRITY": 20, "EXECUTION-FAILED": 30, "REFUSED": 3}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="M4-I1 outcome-free feasibility inventory")
    sub = p.add_subparsers(dest="mode")
    syn = sub.add_parser("synthetic", help="run on a synthetic fixture tree outside the repository")
    syn.add_argument("--fixture-root", type=Path, required=True)
    syn.add_argument("--out", type=Path, required=True)
    real = sub.add_parser("real", help="run on real metadata (requires a committed, approved authorization)")
    real.add_argument("--authorization", type=Path, default=None)
    real.add_argument("--out", type=Path, required=True)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.mode is None:
        build_parser().print_help(sys.stderr)
        print("refusing to run: choose a mode explicitly ('synthetic' or 'real'); there is no default",
              file=sys.stderr)
        return 2
    from src.research.predictive_value.inventory import run_real_inventory, run_synthetic_inventory
    if args.mode == "synthetic":
        result = run_synthetic_inventory(args.fixture_root, args.out)
    else:
        result = run_real_inventory(args.out, args.authorization)
    stream = sys.stdout if result.status in ("GO-ELIGIBLE", "NO GO") else sys.stderr
    print(f"status: {result.status}", file=stream)
    for r in result.reasons:
        print(f"  reason: {r}", file=stream)
    if result.estar_id:
        print(f"estar_id: {result.estar_id}", file=stream)
    return EXIT_CODES.get(result.status, 30)


if __name__ == "__main__":
    sys.exit(main())
