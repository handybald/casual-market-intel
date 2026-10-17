#!/usr/bin/env python3
"""M4-I2-D3 historical trade-eligibility pilot -- command line (POST-INVENTORY DIAGNOSTIC).

Two separated modes; there is NO default mode:

  verify-spec
             Offline: re-derive the frozen specification (sample, 60 request intervals, 239 minute
             identifiers, condition rules, protocol) and check it against the persisted files and their
             frozen SHA-256 identities. Sends nothing, reads no credential.

  real       --authorization FILE --out DIR
             Disabled unless a SEPARATE, committed `m4_trade_pilot_authorization` record accepts it
             (the inventory and timestamp-audit authorizations are refused). Only then are credentials
             read from APCA_API_KEY_ID / APCA_API_SECRET_KEY in the process environment and the frozen
             intervals requested from GET /v2/stocks/trades with feed=sip.

Exit codes: 0 COMPLETE | 12 METHOD-CHECK-FAILED (published; criteria not evaluated)
            21 ACCESS-DENIED (HTTP 401/403; no fallback) | 20 STOP-INTEGRITY (failed manifest published)
            30 EXECUTION-FAILED (nothing published) | 3 REFUSED (nothing sent or published) | 2 usage error.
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
    p = argparse.ArgumentParser(description="M4-I2-D3 trade-eligibility pilot (post-inventory diagnostic)")
    sub = p.add_subparsers(dest="mode")
    sub.add_parser("verify-spec", help="offline check of the frozen pilot specification")
    real = sub.add_parser("real", help="request the frozen intervals (requires a separate committed authorization)")
    real.add_argument("--authorization", type=Path, default=None)
    real.add_argument("--out", type=Path, required=True)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.mode is None:
        build_parser().print_help(sys.stderr)
        print("refusing to run: choose 'verify-spec' or 'real' explicitly; there is no default", file=sys.stderr)
        return 2
    from src.research.trade_pilot.contract import EXIT_CODES, STOP_INTEGRITY
    if args.mode == "verify-spec":
        from src.research.trade_pilot.errors import PilotStop
        from src.research.trade_pilot.spec import load_spec
        try:
            spec = load_spec(REPO_ROOT)
        except PilotStop as exc:
            print(f"status: {STOP_INTEGRITY}\n  reason: {exc.code} {exc.detail}".rstrip(), file=sys.stderr)
            return EXIT_CODES[STOP_INTEGRITY]
        for rel, digest in sorted(spec.identities.items()):
            print(f"{digest}  {rel}")
        print(f"status: SPEC-VERIFIED ({len(spec.windows)} windows, {len(spec.intervals)} intervals, "
              f"{len(spec.minutes)} minutes)")
        return 0
    from src.research.trade_pilot import run_real_pilot
    result = run_real_pilot(args.out, args.authorization)
    stream = sys.stdout if result.status == "COMPLETE" else sys.stderr
    print(f"status: {result.status}", file=stream)
    for r in result.reasons:
        print(f"  reason: {r}", file=stream)
    return EXIT_CODES.get(result.status, 30)


if __name__ == "__main__":
    sys.exit(main())
